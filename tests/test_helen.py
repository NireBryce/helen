"""scripts/helen.py against a throwaway helen and a throwaway consumer."""
import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "scripts" / "helen.py"
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.environ["GIT_CONFIG_GLOBAL"], GIT_CONFIG_NOSYSTEM="1",
           GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=ENV, check=True,
                          capture_output=True, text=True).stdout.strip()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


# A day before the tests make their helen, so that a skill from it is not newer.
OLD = {"GIT_AUTHOR_DATE": "2020-01-02T00:00:00Z",
       "GIT_COMMITTER_DATE": "2020-01-02T00:00:00Z"}


def skill(name, version=0, day="2021-01-01"):
    """A SKILL.md, with the two lines at its end when it has a version."""
    stamp = f"\n_Version: {version}_\n_Last modified: {day}_\n" if version else ""
    return f"---\nname: {name}\ndescription: Does {name}.\n---\n{stamp}"


class Base(unittest.TestCase):
    folder_name = ".helen"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(os.path.realpath(temporary.name))
        self.source = self.tmp / "helen"
        for name in ("one", "two"):
            write(self.source / f"plugins/plug/skills/{name}/SKILL.md",
                  skill(name))
        write(self.source / "plugins/plug/skills/one/scripts/run.py", "1\n")
        write(self.source / "scripts/helen.py", TOOL.read_text())
        git(self.source, "init", "-q", "-b", "main")
        self.first = self.commit("first")
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        self.folder = self.repo / self.folder_name
        self.configure("one")

    def commit(self, message):
        git(self.source, "add", ".")
        git(self.source, "commit", "-qm", message)
        return git(self.source, "rev-parse", "HEAD")

    def configure(self, *names):
        write(self.folder / "config.toml",
              f'skills = {json.dumps(names)}\nsource = "{self.source}"\n')

    def run_(self, *args, tool=TOOL):
        return subprocess.run(["python3", str(tool), *args], cwd=self.repo,
                              env=ENV, capture_output=True, text=True)

    def ok(self, *args, **kwargs):
        result = self.run_(*args, **kwargs)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def fails(self, text, *args):
        result = self.run_(*args)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(text, result.stdout + result.stderr)

    def commit_in_lock(self):
        return json.loads((self.folder / "lock.json").read_text())["commit"]


class SyncTest(Base):
    def test_copies_links_and_checks(self):
        write(self.folder / "skills/local/mine/SKILL.md", skill("mine"))
        self.ok("sync")
        for name in ("one", "mine"):
            text = (self.repo / f".claude/skills/{name}/SKILL.md").read_text()
            self.assertEqual(text, skill(name))
        self.assertTrue((self.repo / ".agents/skills/one/scripts/run.py")
                        .is_file())
        self.assertFalse((self.repo / ".agents/skills/two").exists())
        self.assertEqual(self.commit_in_lock(), self.first)
        self.assertIn("1 shared, 1 local", self.ok("check"))

    def test_a_skills_directory_that_claude_code_reads_instead(self):
        write(self.repo / ".claude/skills/mine/SKILL.md", skill("mine"))
        said = self.ok("sync")
        self.assertIn("left to do: Claude Code does not see one", said)
        self.assertEqual((self.repo / ".claude/skills/mine/SKILL.md").read_text(),
                         skill("mine"))
        self.fails("Claude Code does not see one", "check")
        # A link for each skill does as well as one for the directory.
        (self.repo / ".claude/skills/one").symlink_to("../../.agents/skills/one")
        self.assertNotIn("left to do", self.ok("sync"))
        self.ok("check")

    def test_a_claude_link_that_leads_nowhere(self):
        (self.repo / ".claude").mkdir()
        (self.repo / ".claude/skills").symlink_to("../absent")
        self.assertIn("Claude Code does not see one", self.ok("sync"))
        self.fails("Claude Code does not see one", "check")

    def test_a_commit_of_a_checkout_that_nobody_pushed(self):
        git(self.tmp, "clone", "-q", str(self.source), "fork")
        fork = self.tmp / "fork"
        self.assertNotIn("note:", self.ok("sync", "--from", str(fork)))
        write(fork / "new", "x\n")
        git(fork, "add", ".")
        git(fork, "commit", "-qm", "only here")
        self.assertIn("is in no remote branch", self.ok("sync", "--from", str(fork)))

    def test_the_copied_tool_checks_without_helen(self):
        self.ok("sync")
        shutil.rmtree(self.source)
        self.ok("check", tool=self.folder / "helen.py")

    def test_stays_on_the_locked_commit_until_update(self):
        self.ok("sync")
        write(self.source / "plugins/plug/skills/one/SKILL.md",
              skill("one") + "new\n")
        second = self.commit("second")
        self.ok("sync")
        self.assertEqual(self.commit_in_lock(), self.first)
        self.ok("sync", "--update")
        self.assertEqual(self.commit_in_lock(), second)
        self.assertIn("new", (self.folder / "skills/remote/one/SKILL.md")
                      .read_text())

    def test_dropping_a_skill_removes_its_copy_and_link(self):
        self.configure("one", "two")
        self.ok("sync")
        self.configure("two")
        self.fails("synced but not listed: one", "check")
        self.ok("sync")
        self.assertFalse((self.folder / "skills/remote/one").exists())
        self.assertFalse((self.repo / ".agents/skills/one").is_symlink())
        self.ok("check")

    def test_from_a_dirty_checkout_copies_edits_and_check_fails(self):
        write(self.source / "plugins/plug/skills/one/SKILL.md",
              skill("one") + "draft\n")
        self.ok("sync", "--from", str(self.source))
        self.assertIn("draft", (self.folder / "skills/remote/one/SKILL.md")
                      .read_text())
        self.fails("uncommitted edits", "check")
        self.commit("landed")
        self.ok("sync", "--update")
        self.ok("check")

    def test_refuses_to_overwrite_an_edited_copy(self):
        self.ok("sync")
        copy = self.folder / "skills/remote/one/SKILL.md"
        copy.write_text("mine\n")
        self.fails("edited: skills/remote/one/SKILL.md", "sync")
        self.assertEqual(copy.read_text(), "mine\n")
        self.ok("sync", "--force")
        self.assertEqual(copy.read_text(), skill("one"))

    def stamped(self, version, day="2021-01-01"):
        write(self.source / "plugins/plug/skills/one/SKILL.md", skill("one", version, day))
        return self.commit(f"version {version}")

    def test_refuses_an_older_version_of_a_skill(self):
        self.stamped(2)
        old = self.commit_of_a_branch("old", lambda: self.stamped(1))
        self.ok("sync")
        self.configure_ref("old")
        before = (self.folder / "lock.json").read_text()
        self.fails("one: version 2 (2021-01-01) is here, and helen has version 1", "sync",
                   "--update")
        self.assertEqual((self.folder / "lock.json").read_text(), before)
        self.ok("check")
        self.ok("sync", "--update", "--force")
        self.assertEqual(self.commit_in_lock(), old)

    def test_refuses_a_skill_that_lost_its_version(self):
        self.stamped(2)
        self.commit_of_a_branch("old", lambda: (write(
            self.source / "plugins/plug/skills/one/SKILL.md", skill("one")),
            self.commit("no version")))
        self.ok("sync")
        self.configure_ref("old")
        self.fails("one: version 2 (2021-01-01) is here, and helen has no version", "sync",
                   "--update")

    def test_says_which_versions_changed(self):
        self.stamped(1)
        self.ok("sync")
        self.stamped(2)
        self.assertIn("one: version 1 -> 2", self.ok("sync", "--update"))
        self.assertNotIn("version 2 ->", self.ok("sync"))

    def test_refuses_an_older_helen(self):
        text = (self.source / "scripts/helen.py").read_text()
        older = re.sub(r'^VERSION = ".*"', 'VERSION = "0.0.9"', text, flags=re.M)
        self.assertNotEqual(text, older)
        self.commit_of_a_branch("old", lambda: (
            write(self.source / "scripts/helen.py", older), self.commit("older")))
        self.ok("sync")
        self.configure_ref("old")
        self.fails("is here, and the source has 0.0.9", "sync", "--update")
        self.ok("sync", "--update", "--force")
        lock = json.loads((self.folder / "lock.json").read_text())
        self.assertEqual(lock["version"], "0.0.9")

    def test_a_tenth_version_is_newer_than_a_ninth(self):
        self.stamped(9)
        self.ok("sync")
        self.stamped(10)
        self.ok("sync", "--update")

    def commit_of_a_branch(self, name, change):
        """Run `change` on a branch of helen, and go back. -> the newest commit of it"""
        git(self.source, "switch", "-qc", name)
        change()
        commit = git(self.source, "rev-parse", "HEAD")
        git(self.source, "switch", "-q", "main")
        return commit

    def configure_ref(self, ref):
        config = self.folder / "config.toml"
        config.write_text(config.read_text() + f'ref = "{ref}"\n')

    def test_refuses_to_replace_a_real_skill_directory(self):
        write(self.repo / ".agents/skills/one/SKILL.md", "old copy\n")
        self.fails("not made by sync", "sync")
        self.assertEqual((self.repo / ".agents/skills/one/SKILL.md")
                         .read_text(), "old copy\n")
        self.assertFalse((self.folder / "lock.json").exists())

    def test_refuses_to_replace_a_link_it_did_not_make(self):
        write(self.repo / "store/one/SKILL.md", "kept elsewhere\n")
        link = self.repo / ".agents/skills/one"
        link.parent.mkdir(parents=True)
        link.symlink_to("../../store/one")
        self.fails("not made by sync", "sync")
        self.assertEqual((link / "SKILL.md").read_text(), "kept elsewhere\n")

    def test_links_through_a_skills_directory_that_is_a_link(self):
        (self.repo / "store/deep/skills").mkdir(parents=True)
        (self.repo / ".agents").mkdir(exist_ok=True)
        (self.repo / ".agents/skills").symlink_to("../store/deep/skills")
        self.ok("sync")
        self.assertTrue((self.repo / ".agents/skills/one/SKILL.md").is_file())
        self.ok("check")

    def test_refuses_bad_config(self):
        self.configure("../escape")
        self.fails("list of skill names", "sync")
        self.configure("absent")
        self.fails("no skill named absent", "sync")
        self.configure("one")
        write(self.folder / "skills/local/one/SKILL.md", skill("one"))
        self.fails("both shared and local: one", "sync")

    def test_refuses_a_symlink_in_a_shared_skill(self):
        (self.source / "plugins/plug/skills/one/link").symlink_to("/etc")
        self.commit("link")
        self.fails("holds a symlink", "sync")


class SyncUnderAgentsTest(SyncTest):
    folder_name = ".agents/.helen"

    def test_refuses_two_config_folders(self):
        write(self.repo / ".helen/config.toml", "skills = []\n")
        self.fails("exactly one of", "sync")


class AddTest(Base):
    def setUp(self):
        super().setUp()
        self.ok("sync")
        self.save()

    def save(self, dates=OLD):
        git(self.repo, "add", "-A")
        subprocess.run(["git", "commit", "-qm", "saved"], cwd=self.repo, check=True,
                       env={**ENV, **dates})

    def config(self):
        return (self.folder / "config.toml").read_text()

    def old_copy(self):
        """A skill of the repository's own, that the shared one replaces."""
        path = self.repo / ".agents/skills/two"
        write(path / "SKILL.md", "old copy\n")
        write(path / "scripts/old.py", "1\n")
        self.save()
        return path

    def unchanged(self, text, *args):
        """It fails, and nothing in the repository is different."""
        def state():
            return (git(self.repo, "status", "--porcelain", "--ignored"),
                    git(self.repo, "diff"))
        before = state()
        self.fails(text, "add", *args)
        self.assertEqual(state(), before)

    def test_adds_a_skill(self):
        before = self.config()
        said = self.ok("add", "two")
        self.assertEqual(self.config(), before.replace('["one"]',
                                                       '["one", "two"]'))
        self.assertEqual((self.repo / ".claude/skills/two/SKILL.md")
                         .read_text(), skill("two"))
        self.assertIn(f"added two to {self.folder_name}/config.toml", said)
        self.assertNotIn("removed", said)
        self.ok("check")

    def test_adds_the_first_skill_to_a_repository(self):
        shutil.rmtree(self.repo)
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        self.configure()
        write(self.repo / ".agents/skills/two/SKILL.md", "old copy\n")
        self.save()
        self.ok("add", "two")
        self.assertEqual(self.commit_in_lock(), self.first)
        self.ok("check")

    def test_replaces_an_old_copy(self):
        old = self.old_copy()
        said = self.ok("add", "two")
        self.assertTrue(old.is_symlink())
        self.assertEqual((old / "SKILL.md").read_text(), skill("two"))
        self.assertFalse((old / "scripts/old.py").exists())
        self.assertIn("removed .agents/skills/two", said)
        self.assertIn("git show HEAD:.agents/skills/two/SKILL.md", said)
        self.assertIn(f"{self.folder_name}/skills/extensions/two.md", said)
        self.ok("check")

    def helens_two(self, day):
        write(self.source / "plugins/plug/skills/two/SKILL.md", skill("two", 1, day))
        self.commit("stamped")

    def test_refuses_to_replace_a_skill_that_was_committed_later(self):
        self.helens_two("2021-01-01")
        self.old_copy()
        write(self.repo / ".agents/skills/two/scripts/old.py", "2\n")
        self.save(dates={})
        self.unchanged("helen's two is from 2021-01-01", "two", "--update")
        self.ok("add", "two", "--update", "--force")
        self.ok("check")

    def test_refuses_to_replace_a_skill_with_a_later_date(self):
        self.helens_two("2021-01-01")
        write(self.repo / ".agents/skills/two/SKILL.md", skill("two", 7, "2021-01-02"))
        self.save()
        self.unchanged(".agents/skills/two is from 2021-01-02", "two", "--update")

    def test_the_same_day_does_not_say_which_one_is_newer(self):
        self.helens_two("2021-01-02")
        write(self.repo / ".agents/skills/two/SKILL.md", skill("two", 1, "2021-01-02"))
        self.save()
        self.unchanged("helen's two is from 2021-01-02", "two", "--update")

    def test_replaces_a_skill_with_an_earlier_date(self):
        self.helens_two("2021-01-03")
        write(self.repo / ".agents/skills/two/SKILL.md", skill("two", 9, "2021-01-02"))
        self.save()
        self.ok("add", "two", "--update")

    def test_an_extension_that_exists_is_not_asked_for(self):
        self.old_copy()
        write(self.folder / "skills/extensions/two.md", "x")
        self.assertNotIn("extensions/two.md", self.ok("add", "two"))

    def test_replaces_a_local_skill(self):
        write(self.folder / "skills/local/two/SKILL.md", "old copy\n")
        self.ok("sync")
        self.save()
        self.assertIn(f"removed {self.folder_name}/skills/local/two",
                      self.ok("add", "two"))
        self.assertFalse((self.folder / "skills/local/two").exists())
        self.assertIn("2 shared, 0 local", self.ok("check"))

    def test_replaces_a_link_and_keeps_what_it_points_at(self):
        write(self.repo / "store/two/SKILL.md", "kept elsewhere\n")
        (self.repo / ".agents/skills/two").symlink_to("../../store/two")
        self.save()
        said = self.ok("add", "two")
        self.assertIn("store/two is still there", said)
        self.assertEqual((self.repo / "store/two/SKILL.md").read_text(),
                         "kept elsewhere\n")
        self.ok("check")

    def test_replaces_through_a_skills_directory_that_is_a_link(self):
        old = self.old_copy()
        (self.repo / "store").mkdir()
        old.parent.rename(self.repo / "store/skills")
        (self.repo / "store/skills/one").unlink()       # made for the old place
        old.parent.symlink_to("../store/skills")
        self.ok("sync")
        self.save()
        self.assertIn("removed store/skills/two", self.ok("add", "two"))
        self.ok("check")

    def test_refuses_to_remove_what_git_does_not_hold(self):
        old = self.old_copy()
        (old / "SKILL.md").write_text("edited\n")
        self.unchanged("SKILL.md", "two")
        git(self.repo, "checkout", ".")
        write(old / "notes", "x")
        self.unchanged("notes", "two")
        git(self.repo, "add", ".")
        self.unchanged("notes", "two")
        git(self.repo, "reset", "-q")
        write(self.repo / ".git/info/exclude", "notes\n")
        self.unchanged("notes", "two")
        (old / "notes").unlink()
        write(old / "scripts/__pycache__/old.pyc", "x")
        write(self.repo / ".git/info/exclude", "__pycache__\n")
        self.ok("add", "two")

    def test_another_skill_that_is_shared_and_local_still_stops_it(self):
        for name in ("one", "two"):
            write(self.folder / f"skills/local/{name}/SKILL.md", skill(name))
        self.save()
        self.unchanged("both shared and local: one", "two")

    def test_refusals_change_nothing(self):
        self.old_copy()
        self.unchanged("lists one already", "one")
        self.unchanged("no skill named absent", "absent")
        self.unchanged("not the name of a skill", "../two")
        write(self.folder / "skills/remote/one/SKILL.md", "mine\n")
        self.unchanged("edited: ", "two")
        git(self.repo, "checkout", ".")
        shutil.move(self.source, self.tmp / "gone")
        self.unchanged("clone", "two")

    def test_stays_on_the_locked_commit_unless_told(self):
        write(self.source / "plugins/plug/skills/three/SKILL.md",
              skill("three"))
        second = self.commit("second")
        self.unchanged("--update", "three")
        self.ok("add", "two")
        self.assertEqual(self.commit_in_lock(), self.first)
        self.ok("add", "three", "--update")
        self.assertEqual(self.commit_in_lock(), second)

    def test_from_a_local_checkout(self):
        write(self.source / "plugins/plug/skills/three/SKILL.md",
              skill("three"))
        self.ok("add", "three", "--from", str(self.source))
        self.fails("uncommitted edits", "check")

    def test_how_the_list_is_edited(self):
        for before, after in (
                ('skills = []', 'skills = ["two"]'),
                ("skills = ['one']  # why", "skills = ['one', \"two\"]  # why"),
                ('skills = ["one", ]', 'skills = ["one", "two", ]'),
                # A comment stays on the line of its skill.
                ('skills = [\n  "one", # why\n]',
                 'skills = [\n  "one", # why\n  "two",\n]'),
                ('skills = [\n  "one" # why\n]',
                 'skills = [\n  "one", # why\n  "two"\n]'),
                ('# skills = ["x"]\nskills = ["one"]\n[one]\nskills = ["x"]',
                 '# skills = ["x"]\nskills = ["one", "two"]\n[one]\n'
                 'skills = ["x"]'),
                ('skills = [\n  "one",\n]', 'skills = [\n  "one",\n  "two",\n]'),
                ('skills = [\n  "one"\n]', 'skills = [\n  "one",\n  "two"\n]')):
            with self.subTest(before=before):
                path = self.folder / "config.toml"
                source = f'source = "{self.source}"\n'
                path.write_text(source + before + "\n")
                self.ok("sync")
                self.ok("add", "two")
                self.assertEqual(path.read_text(), source + after + "\n")

    def test_a_sorted_list_stays_sorted(self):
        for name in ("alpha", "zeta"):
            write(self.source / f"plugins/plug/skills/{name}/SKILL.md",
                  skill(name))
        self.commit("more")
        self.configure("one", "zeta")
        self.ok("sync", "--update")
        self.ok("add", "two")
        self.assertIn('["one", "two", "zeta"]', self.config())
        self.ok("add", "alpha")
        self.assertIn('["alpha", "one", "two", "zeta"]', self.config())
        self.configure("zeta", "one")
        self.ok("sync")
        self.ok("add", "two")
        self.assertIn('["zeta", "one", "two"]', self.config())

    def test_a_list_it_cannot_edit(self):
        path = self.folder / "config.toml"
        path.write_text('skills = [ # like "this" ]\n"one"]\n'
                        f'source = "{self.source}"\n')
        self.ok("sync")
        self.unchanged("by hand", "two")


class AddUnderAgentsTest(AddTest):
    folder_name = ".agents/.helen"


class CheckTest(Base):
    def test_reports_each_kind_of_drift(self):
        self.fails("no lock.json", "check")
        self.ok("sync")
        remote = self.folder / "skills/remote/one"
        cases = (
            ("edited: ", lambda: write(remote / "SKILL.md", "x")),
            ("missing: ", (remote / "scripts/run.py").unlink),
            ("not from helen: ", lambda: write(remote / "extra.md", "x")),
            ("not linked: ", (self.repo / ".agents/skills/one").unlink),
            ("extension of no listed skill: oen.md", lambda: write(
                self.folder / "skills/extensions/oen.md", "x")),
        )
        for text, break_it in cases:
            with self.subTest(text=text):
                self.ok("sync", "--force")
                break_it()
                self.fails(text, "check")

    def test_an_extension_of_a_listed_skill_passes(self):
        self.ok("sync")
        write(self.folder / "skills/extensions/one.md", "x")
        self.ok("check")


    def test_several_repositories(self):
        """An edit in the first one is not hidden by the second one."""
        self.ok("sync")
        other = self.tmp / "other"
        shutil.copytree(self.repo, other, symlinks=True)
        write(self.folder / "helen.py", "edited\n")
        for places in ((self.repo, other), (other, self.repo)):
            options = [word for place in places for word in ("--repo", str(place))]
            self.fails("edited: helen.py", "check", *options)
        self.ok("check", "--repo", str(other), "--repo", str(other))


class SharedPythonTest(unittest.TestCase):
    """helen.py and its scripts are copied into other repositories, which lint them."""

    def test_no_lambda_is_assigned_to_a_name(self):
        root = Path(__file__).resolve().parents[1]
        files = [root / "scripts/helen.py", *root.glob(".agents/skills/*/scripts/*.py"),
                 *root.glob("managed-files/**/*.py")]
        # A file in managed-files/ can hold `@name@` where a setting goes.
        found = [f"{path.relative_to(root)}:{node.lineno}"
                 for path in files
                 for node in ast.walk(ast.parse(re.sub(r"@[\w-]+@", "0", path.read_text())))
                 if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Lambda)]
        self.assertGreater(len(files), 10)
        self.assertEqual(found, [], "use def: ruff's E731 fails in a repository that lints this")


class HelpTest(unittest.TestCase):
    """Every command of helen.py describes itself in --help."""

    def test_every_command_has_a_description(self):
        spec = importlib.util.spec_from_file_location("helen_command_line", TOOL)
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        queue, names = [tool.build_parser()], []
        while queue:
            for action in queue.pop()._actions:
                choices = getattr(action, "choices", None)
                if isinstance(choices, dict):
                    for name, child in choices.items():
                        self.assertTrue(child.description, f"{name} has no description")
                        names.append(name)
                        queue.append(child)
        # Four commands of the skills, six kinds, four parts for each kind, and portals decide.
        self.assertEqual(len(names), 4 + 6 + 6 * 4 + 1)


class ListTest(unittest.TestCase):
    def test_prints_each_path(self):
        result = subprocess.run(["python3", str(TOOL), "list"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        paths = [path.resolve() for path in ROOT.glob("plugins/*/skills/*/SKILL.md")]
        self.assertTrue(paths)
        for path in paths:
            self.assertIn(str(path), result.stdout)


if __name__ == "__main__":
    unittest.main()
