"""scripts/hellen.py against a throwaway hellen and a throwaway consumer."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "scripts" / "hellen.py"
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
           GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=ENV, check=True,
                          capture_output=True, text=True).stdout.strip()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def skill(name):
    return f"---\nname: {name}\ndescription: Does {name}.\n---\n"


class Base(unittest.TestCase):
    folder_name = ".hellen"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(os.path.realpath(temporary.name))
        self.source = self.tmp / "hellen"
        for name in ("one", "two"):
            write(self.source / f"plugins/plug/skills/{name}/SKILL.md",
                  skill(name))
        write(self.source / "plugins/plug/skills/one/scripts/run.py", "1\n")
        write(self.source / "scripts/hellen.py", TOOL.read_text())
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

    def test_the_copied_tool_checks_without_hellen(self):
        self.ok("sync")
        shutil.rmtree(self.source)
        self.ok("check", tool=self.folder / "hellen.py")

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
    folder_name = ".agents/.hellen"

    def test_refuses_two_config_folders(self):
        write(self.repo / ".hellen/config.toml", "skills = []\n")
        self.fails("exactly one of", "sync")


class CheckTest(Base):
    def test_reports_each_kind_of_drift(self):
        self.fails("no lock.json", "check")
        self.ok("sync")
        remote = self.folder / "skills/remote/one"
        cases = (
            ("edited: ", lambda: write(remote / "SKILL.md", "x")),
            ("missing: ", (remote / "scripts/run.py").unlink),
            ("not from hellen: ", lambda: write(remote / "extra.md", "x")),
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


class ListTest(unittest.TestCase):
    def test_prints_each_path(self):
        result = subprocess.run(["python3", str(TOOL), "list"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for path in ROOT.glob("plugins/*/skills/*/SKILL.md"):
            self.assertIn(str(path), result.stdout)


if __name__ == "__main__":
    unittest.main()
