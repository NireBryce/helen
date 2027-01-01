"""`helen.py checks`, and each check in `managed-files/checks/`, as `sync` writes it."""
import datetime
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# GitHub Actions says there which event it is, and `skill_stamps.py` reads that.
ENV = {**{name: value for name, value in os.environ.items()
          if not name.startswith("GITHUB_")},
       "GIT_CONFIG_GLOBAL": os.environ["GIT_CONFIG_GLOBAL"], "GIT_CONFIG_NOSYSTEM": "1"}


class CheckCase(unittest.TestCase):
    """A repository with a check in `.agents/checks/`. `script` is that file as a module."""
    config = file = ""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(os.path.realpath(temporary.name)) / "repo"
        (self.repo / ".helen").mkdir(parents=True)
        self.git("init", "-q", "-b", "main")
        if self.config:
            self.helen("sync", self.config)
            path = self.repo / ".agents/checks" / self.file
            specification = importlib.util.spec_from_file_location(path.stem, path)
            self.script = importlib.util.module_from_spec(specification)
            before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
            specification.loader.exec_module(self.script)
            sys.dont_write_bytecode = before

    def git(self, *args, env=ENV):
        return subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c",
                               "user.email=t@t", *args], check=True, env=env,
                              capture_output=True, text=True).stdout.strip()

    def helen(self, part, config=None, status=0):
        if config is not None:
            (self.repo / ".helen/config.toml").write_text("skills = []\n" + config)
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "scripts/helen.py"), "checks", part, "--repo",
             str(self.repo), *(("--from", str(ROOT)) if part != "check" else ())],
            capture_output=True, text=True, env=ENV)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        self.git("add", name)
        return path

    def run_check(self, *args, cwd=None, env=ENV):
        result = subprocess.run([str(self.repo / ".agents/checks" / self.file), *args],
                                cwd=cwd or self.repo, capture_output=True, text=True, env=env)
        self.assertNotIn("Traceback", result.stderr)
        return result.returncode, result.stdout + result.stderr


class ChecksTest(CheckCase):
    ALL = '[checks]\nnames = ["no-faces", "short-names", "trailers"]\n'

    def test_sync_writes_them(self):
        self.helen("sync", self.ALL)
        folder = self.repo / ".agents/checks"
        self.assertEqual(sorted(path.name for path in folder.iterdir()),
                         ["check_trailers.py", "no_faces.py", "short_names.py"])
        for path in folder.iterdir():
            self.assertTrue(os.access(path, os.X_OK))
            self.assertIn("Written by `helen.py checks sync`", path.read_text())
            self.assertNotIn("#: ", path.read_text())

    def test_a_check_that_is_not_listed_any_more(self):
        self.helen("sync", self.ALL)
        self.assertIn("removed .agents/checks/no_faces.py",
                      self.helen("sync", '[checks]\nnames = ["trailers"]\n'))

    def test_an_edited_copy(self):
        self.helen("sync", self.ALL)
        (self.repo / ".agents/checks/no_faces.py").write_text("")
        self.assertIn("edited: .agents/checks/no_faces.py", self.helen("check", status=1))

    def test_an_older_copy_in_another_place(self):
        self.write("tools/no_faces.py", "")
        self.write("tools/other.py", "")
        for part in ("compare", "sync"):
            said = self.helen(part, self.ALL)
            self.assertIn("tools/no_faces.py has the name of a shared check", said)
            self.assertNotIn("other.py", said)
        self.assertNotIn(".agents/checks/no_faces.py has", self.helen("compare"))

    def test_from_another_repository(self):
        other = self.repo.parent / "other"
        (other / ".agents/checks").mkdir(parents=True)
        (other / ".agents/checks/my_check.py").write_text("#!/usr/bin/env python3\n")
        for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c",
                                                     "user.email=t@t", "commit", "-qm", "one"]):
            subprocess.run(["git", "-C", str(other), *args], check=True, env=ENV)
        (self.repo / ".helen/config.toml").write_text(
            'skills = []\n[checks]\nsource = "acme/other"\ntrusted = ["acme/other"]\n'
            'names = ["my-check"]\n')
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts/helen.py"), "checks", "sync",
                        "--repo", str(self.repo), "--from", str(other)], check=True, env=ENV,
                       capture_output=True)
        self.assertTrue((self.repo / ".agents/checks/my_check.py").is_file())


class NoFacesTest(CheckCase):
    config, file = '[checks]\nnames = ["no-faces"]\n', "no_faces.py"

    def assert_one_face(self, line, face):
        self.assertEqual(self.script.faces_in(line), [face], line)

    def test_catches_kaomoji(self):
        for face in ["(◕‿◕)", "(´・ω・`)", "ಠ_ಠ", "┻━┻", "(╥﹏╥)", "ヽ(°〇°)ﾉ"]:
            self.assert_one_face(f"pleased {face} ok", face)

    def test_catches_table_flip_as_two_tokens(self):
        self.assertEqual(self.script.faces_in("(╯°□°)╯︵ ┻━┻"),
                         ["(╯°□°)╯︵", "┻━┻"])

    def test_catches_shrug(self):
        self.assert_one_face("dunno ¯\\_(ツ)_/¯", "¯\\_(ツ)_/¯")

    def test_catches_ascii_faces(self):
        for face in [":)", ":-(", ";D", ":P", ":/", ":3", "^_^", "^^",
                     ">_<", "o_O", "-_-", "T_T", "<3", "XD"]:
            self.assert_one_face(f"done {face}", face)
            self.assert_one_face(f"{face} done", face)
            self.assert_one_face(f"done {face}.", face)

    def test_leaves_code_and_prose_alone(self):
        for line in [
            "see https://example.com/a",
            "f = x: (y)",
            "echo ${foo:-bar}",
            "  ];",
            "for x in y; do:",
            "temp 40°C and 3·4",
            "a → b — c",
            "arr[i:]",
            "C:\\Users",
            "regex [^_^]",
            "x ^ y",
            "version 0.0 on port 80",
            "result = f(a);",
        ]:
            self.assertEqual(self.script.faces_in(line), [], line)

    def test_allow_marker_skips_the_line(self):
        self.assertEqual(self.script.faces_in(":) no-faces: allow"), [])

    def test_a_message(self):
        for text, status in (("fix: the thing (◕‿◕)\n", 1), ("fix: the thing\n# :) x\n", 0),
                             ("🤖 Co-written by an LLM agent\n", 0)):
            with self.subTest(text=text):
                message = self.repo.parent / "message"
                message.write_text(text, encoding="utf-8")
                self.assertEqual(self.run_check("message", str(message))[0], status)

    def test_the_files_that_git_tracks(self):
        self.git("add", "-A")
        self.assertEqual(self.run_check()[0], 0)
        self.write("image.bin", "").write_bytes(b"\xff ^_^")
        (self.repo / "untracked.md").write_text("^_^\n")
        self.assertEqual(self.run_check("check")[0], 0)
        self.write("page.md", "fine\x0cfine\nnot fine ^_^\n")
        status, said = self.run_check("check", cwd=self.repo.parent)
        self.assertEqual(status, 1)
        self.assertIn("page.md:2: ^_^", said)

    def test_a_file_that_is_named(self):
        page = self.repo / "page.md"
        page.write_text("^_^\n")
        self.assertEqual(self.run_check("check", str(page))[0], 1)

    def test_wrong_use(self):
        self.assertEqual(self.run_check("message")[0], 2)


class ShortNamesTest(CheckCase):
    config = ('[checks]\nnames = ["short-names"]\n[checks.short-names]\n'
              'baseline = "tools/baseline.json"\nexclude = ["vendor/"]\n')
    file = "short_names.py"

    def names_in(self, source):
        return [name for _, name in self.script.find_sites(source)]

    def test_catches_assignment_loop_and_comprehension_names(self):
        source = (
            "r = 1\n"
            "for p in range(3):\n"
            "    pass\n"
            "values = [m for m in range(3)]\n"
        )
        self.assertEqual(sorted(self.names_in(source)), ["m", "p", "r"])  # one per name per line

    def test_catches_parameters_and_lambda_parameters(self):
        source = "def run(a, *b, c=1, **d):\n    return lambda e: e\n"
        self.assertEqual(sorted(set(self.names_in(source))), ["a", "b", "c", "d", "e"])

    def test_catches_except_names(self):
        source = "try:\n    pass\nexcept OSError as e:\n    raise\n"
        self.assertEqual(self.names_in(source), ["e"])

    def test_catches_names_in_patterns(self):
        source = ("match value:\n    case [a, *b]: pass\n    case {'x': c, **d}: pass\n"
                  "    case int() as e: pass\n    case [first, *_]: pass\n")
        self.assertEqual(self.names_in(source), ["a", "b", "c", "d", "e"])

    def test_catches_function_class_and_import_alias_names(self):
        source = "import json as j\n\n\ndef f():\n    pass\n\n\nclass C:\n    pass\n"
        self.assertEqual(sorted(self.names_in(source)), ["C", "f", "j"])

    def test_ignores_underscore_and_longer_names(self):
        source = "for _ in range(3):\n    pass\nresult = [item for item in 'ab']\n"
        self.assertEqual(self.names_in(source), [])

    def test_ignores_letters_in_strings_and_comments(self):
        source = "# r = 1\ntext = 'p = 2'\nf'{text}'\n"
        self.assertEqual(self.names_in(source), [])

    def test_ignores_attribute_names(self):
        source = "result = point.x + point.y\n"
        self.assertEqual(self.names_in(source), [])

    def test_catches_names_inside_f_strings(self):
        source = "n = 2\nprint(f'{n}')\n"
        self.assertEqual(self.names_in(source), ["n", "n"])

    def test_pragma_skips_only_its_line(self):
        source = "x = 1  # short-name: ok\ny = 2\n"
        self.assertEqual(self.names_in(source), ["y"])

    def test_reports_line_numbers(self):
        self.assertEqual(self.script.find_sites("ok = 1\nr = 2\n"), [(2, "r")])

    def test_syntax_error_propagates(self):
        with self.assertRaises(SyntaxError):
            self.script.find_sites("def (:\n")

    def test_the_baseline_only_shrinks(self):
        self.write("vendor/copied.py", "a = 1\n")
        self.assertEqual(self.run_check("check")[0], 0)
        self.write("old.py", "a = 1\nb = 2\n")
        status, said = self.run_check("check")
        self.assertEqual(status, 1)
        self.assertIn("old.py: 2 one-character name(s)", said)
        self.assertIn("old.py:2: b", self.run_check("list")[1])
        self.assertEqual(self.run_check("list", "old.py", cwd=self.repo.parent)[0], 0)
        (self.repo / "tools").mkdir()
        self.assertEqual(self.run_check("update")[0], 0)
        self.assertEqual(json.loads((self.repo / "tools/baseline.json").read_text()),
                         {"old.py": 2})
        self.assertEqual(self.run_check("check")[0], 0)
        for text in ("a = 1\n", "", "a = b = c = 1\n"):
            self.write("old.py", text)
            self.assertEqual(self.run_check("check")[0], 1, text)

    def test_in_a_git_hook_of_a_worktree(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "one")
        tree = self.repo.parent / "tree"
        self.git("worktree", "add", "-q", str(tree))
        (tree / "new.py").write_text("a = 1\n")
        subprocess.run(["git", "-C", str(tree), "add", "new.py"], check=True, env=ENV)
        inside = subprocess.run(["git", "-C", str(tree), "rev-parse", "--absolute-git-dir"],
                                capture_output=True, text=True, env=ENV).stdout.strip()
        result = subprocess.run([str(tree / ".agents/checks/short_names.py"), "check"],
                                cwd=tree, env={**ENV, "GIT_DIR": inside},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("new.py: 1 one-character", result.stderr)

    def test_a_file_that_does_not_parse(self):
        self.write("broken.py", "def (:\n")
        self.write("vendor/broken.py", "def (:\n")
        status, said = self.run_check("check")
        self.assertEqual(status, 1, said)
        self.assertIn("skipped broken.py", said)
        self.assertNotIn("vendor", said)

    def test_a_file_that_is_deleted_and_still_in_the_index(self):
        self.write("old.py", "a = 1\n")
        self.assertEqual(self.run_check("update")[0], 0)
        self.write("gone.py", "value = 1\n").unlink()
        self.assertEqual(self.run_check("check")[0], 0)
        (self.repo / "old.py").unlink()
        self.assertIn("old.py: now clean (or removed)", self.run_check("check")[1])
        self.assertEqual(self.run_check("update")[0], 0)
        self.assertEqual(self.run_check("check")[0], 0)

    def test_update_keeps_the_number_of_a_file_that_does_not_parse(self):
        self.write("old.py", "a = b = 1\n")
        self.write("other.py", "a = 1\n")
        self.assertEqual(self.run_check("update")[0], 0)
        self.write("old.py", "def (:\n")
        self.write("other.py", "")
        status, said = self.run_check("check")
        self.assertEqual(status, 1)
        self.assertNotIn("old.py: now clean", said)
        self.assertEqual(self.run_check("update")[0], 0)
        self.assertEqual(json.loads((self.repo / "tools/baseline.json").read_text()),
                         {"old.py": 2})

    def test_without_settings(self):
        self.helen("sync", '[checks]\nnames = ["short-names"]\n')
        self.write("vendor/copied.py", "a = 1\n")
        self.assertEqual(self.run_check("check")[0], 1)
        self.assertEqual(self.run_check("update")[0], 0)
        self.assertTrue((self.repo / ".agents/short-names-baseline.json").is_file())

    def test_wrong_use(self):
        self.assertEqual(self.run_check("remove")[0], 2)


    def test_list_goes_on_after_a_file_that_does_not_parse(self):
        self.write("bad.py", "def (:\n")
        self.write("short.py", "x = 1\n")
        status, said = self.run_check("list")
        self.assertEqual(status, 0, said)
        self.assertIn("short.py:1: x", said)
        self.assertIn("skipped bad.py", said)

    def test_update_makes_the_folder_of_the_baseline(self):
        self.helen("sync", '[checks]\nnames = ["short-names"]\n[checks.short-names]\n'
                           'baseline = "new/names.json"\n')
        self.write("short.py", "x = 1\n")
        status, said = self.run_check("update")
        self.assertEqual(status, 0, said)
        self.assertEqual(self.run_check("check")[0], 0)


class SkillStampsTest(CheckCase):
    config, file = '[checks]\nnames = ["skill-stamps"]\n', "skill_stamps.py"

    def setUp(self):
        super().setUp()
        self.today = self.script.today().isoformat()
        self.skill("one", "text", 3, "2021-01-01")
        self.write(".agents/skills/one/scripts/run.py", "1\n")
        self.commit()
        self.git("branch", "base")

    def skill(self, name, text, version=0, day="", folder=".agents/skills"):
        lines = ([f"_Version: {version}_"] if version else []) \
            + ([f"_Last modified: {day}_"] if day else [])
        end = "\n" + "\n".join(lines) + "\n" if lines else ""
        self.write(f"{folder}/{name}/SKILL.md", f"# {name}\n\n{text}\n{end}")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "change", env={
            **ENV, "GIT_COMMITTER_DATE": "2022-02-02T23:30:00-0500"})

    def finds(self, text, *args):
        status, said = self.run_check(*(args or ("--base", "base")))
        self.assertEqual(status, 1, said)
        self.assertIn(text, said)

    def passes(self, *args):
        status, said = self.run_check(*(args or ("--base", "base")))
        self.assertEqual(status, 0, said)
        return said

    def end_of(self, name, folder=".agents/skills"):
        return (self.repo / folder / name / "SKILL.md").read_text().splitlines()[-2:]

    def update(self, *args):
        return self.passes("update", *(args or ("--base", "base")))

    def test_a_skill_that_did_not_change(self):
        self.assertEqual(self.passes(), "")
        self.assertEqual(self.update(), "")

    def test_a_change_needs_a_higher_version(self):
        self.skill("one", "other text", 3, "2021-01-01")
        self.finds("one/SKILL.md: changed, and still has version 3")
        self.skill("one", "other text", 4, "2021-01-01")
        self.passes()

    def test_a_change_to_a_script_counts(self):
        self.write(".agents/skills/one/scripts/run.py", "2\n")
        self.finds("changed, and still has version 3")
        self.commit()
        self.finds("changed, and still has version 3")

    def test_update_adds_one_for_each_branch(self):
        self.skill("one", "other text", 3, "2021-01-01")
        self.assertIn(f"one: version 4, {self.today}", self.update())
        self.assertEqual(self.end_of("one"),
                         ["_Version: 4_", f"_Last modified: {self.today}_"])
        self.commit()
        self.write(".agents/skills/one/scripts/run.py", "3\n")
        self.assertEqual(self.update(), "")
        self.passes()

    def test_two_branches_with_the_same_version(self):
        self.skill("one", "theirs", 4, "2021-01-02")
        self.commit()
        self.git("branch", "-f", "base")
        self.skill("one", "theirs and ours", 4, "2021-01-02")
        self.finds("changed, and still has version 4")
        self.update()
        self.assertEqual(self.end_of("one")[0], "_Version: 5_")

    def test_a_version_or_a_date_that_goes_back(self):
        self.skill("one", "text", 2, "2021-01-01")
        self.finds("went back from version 3 to 2")
        self.skill("one", "other", 4, "2020-01-01")
        self.finds("its date went back from 2021-01-01 to 2020-01-01")

    def test_dates_that_cannot_be_right(self):
        self.skill("one", "text", 3, "2999-01-01")
        self.finds("has a date in the future: 2999-01-01")
        self.skill("one", "text", 3, "2021-02-30")
        self.finds("has a date that does not exist: 2021-02-30")
        self.update()
        self.passes()

    def test_a_date_from_another_time_zone(self):
        tomorrow = self.script.today() + datetime.timedelta(days=1)
        self.skill("one", "text", 3, tomorrow.isoformat())
        self.passes()
        self.skill("one", "text", 3, (tomorrow + datetime.timedelta(days=1)).isoformat())
        self.finds("has a date in the future")

    def test_a_skill_without_a_stamp(self):
        self.skill("two", "text")
        self.skill("three", "text", 0, "2021-03-03")
        self.commit()
        self.git("branch", "-f", "base")
        self.finds("two/SKILL.md: has no version and date at its end")
        self.finds("three/SKILL.md: has no version and date at its end")
        # The day of the commit on this computer, and the date that was there.
        self.assertEqual(self.run_check("update", "--base", "base",
                                        env={**ENV, "TZ": "UTC"})[0], 0)
        self.assertEqual(self.end_of("two"), ["_Version: 1_", "_Last modified: 2022-02-03_"])
        self.assertEqual(self.end_of("three"),
                         ["_Version: 1_", "_Last modified: 2021-03-03_"])
        text = (self.repo / ".agents/skills/three/SKILL.md").read_text()
        self.assertEqual(text, "# three\n\ntext\n\n_Version: 1_\n_Last modified: 2021-03-03_\n")
        self.passes()

    def test_a_new_skill_that_is_not_in_git_yet(self):
        path = self.repo / ".agents/skills/two/SKILL.md"
        path.parent.mkdir()
        path.write_text("# two\n")
        self.finds("two/SKILL.md: has no version and date")
        self.update()
        self.assertEqual(self.end_of("two"), ["_Version: 1_", f"_Last modified: {self.today}_"])

    def test_a_skill_that_moves_keeps_its_version(self):
        (self.repo / "more").mkdir()
        self.git("mv", ".agents/skills/one", "more/one")
        both = ("--base", "base", "--folder", ".agents/skills", "--folder", "more")
        self.passes("check", *both)
        self.skill("one", "text", 1, "2021-01-01", folder="more")
        self.finds("went back from version 3 to 1", "check", *both)

    def test_a_link_is_not_read(self):
        self.write("copies/two/SKILL.md", "# two\n")
        (self.repo / ".agents/skills/two").symlink_to("../../copies/two")
        self.commit()
        self.passes()

    def test_without_a_base(self):
        self.finds("there is no branch origin/HEAD here", "check")
        self.finds("there is no branch origin/HEAD here", "update")
        self.finds("there is no branch nothing here", "--base", "nothing")

    def test_a_folder_that_does_not_exist(self):
        for command in ("check", "update"):
            status, said = self.run_check(command, "--base", "base", "--folder",
                                          ".agents/skills", "--folder", "no/such")
            self.assertEqual(status, 2, said)
            self.assertIn("no/such", said)

    def test_a_folder_outside_the_repository(self):
        status, said = self.run_check("--base", "base", "--folder", str(self.repo.parent))
        self.assertEqual(status, 1, said)
        self.assertIn("git cannot list the files", said)

    def test_a_second_change_gets_a_new_date(self):
        self.skill("one", "other", 4, "2021-01-05")
        self.passes()
        self.update()
        self.assertEqual(self.end_of("one"),
                         ["_Version: 4_", f"_Last modified: {self.today}_"])

    def test_a_pull_request_on_github(self):
        self.git("switch", "-qc", "topic")
        self.skill("one", "topic", 4, "2021-01-02")
        self.commit()
        self.git("switch", "-q", "main")
        self.write("other.txt", "x")
        self.commit()
        self.git("merge", "-q", "--no-edit", "topic")
        env = {**ENV, "GITHUB_EVENT_NAME": "pull_request",
               "GITHUB_SHA": self.git("rev-parse", "HEAD")}
        # The branch that is named can be missing there.
        self.assertEqual(self.run_check("--base", "origin/main", env=env), (0, ""))
        self.skill("one", "topic", 3, "2021-01-02")
        self.assertEqual(self.run_check("--base", "origin/main", env=env)[0], 1)

    def test_a_pull_request_whose_own_last_commit_is_a_merge(self):
        # A job can check out the branch itself. Its first parent is not the other branch.
        self.git("switch", "-qc", "topic")
        self.skill("one", "topic", 3, "2021-01-01")
        self.commit()
        self.git("switch", "-q", "main")
        self.write("other.txt", "x")
        self.commit()
        self.git("branch", "-f", "base")
        self.git("switch", "-q", "topic")
        self.git("merge", "-q", "--no-edit", "main")
        env = {**ENV, "GITHUB_EVENT_NAME": "pull_request", "GITHUB_SHA": "0" * 40}
        status, said = self.run_check("--base", "base", env=env)
        self.assertEqual(status, 1, said)
        self.assertIn("changed, and still has version 3", said)

    def test_a_pull_request_without_its_history(self):
        shallow = self.repo.parent / "shallow"
        self.write("other.txt", "x")
        self.commit()
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{self.repo}",
                        str(shallow)], check=True, env=ENV)
        self.repo = shallow
        self.git("remote", "set-head", "origin", "-d")
        env = {**ENV, "GITHUB_EVENT_NAME": "pull_request",
               "GITHUB_SHA": self.git("rev-parse", "HEAD")}
        status, said = self.run_check(env=env)
        self.assertEqual(status, 1, said)
        self.assertIn("fetch-depth", said)

    def test_in_a_git_hook(self):
        env = {**ENV, "GIT_DIR": str(self.repo.parent / "elsewhere")}
        self.assertEqual(self.run_check("--base", "base", env=env)[0], 0)


class TrailersTest(CheckCase):
    config, file = '[checks]\nnames = ["trailers"]\n', "check_trailers.py"

    def assertFlagged(self, line):
        self.assertEqual(self.script.bad_trailers(f"subject\n\n{line}\n"),
                         [line], line)

    def assertPasses(self, line):
        self.assertEqual(self.script.bad_trailers(f"subject\n\n{line}\n"),
                         [], line)

    def test_canonical_passes(self):
        self.assertPasses("Co-Authored-By: Claude")

    def test_model_and_email_flagged(self):
        self.assertFlagged(
            "Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>")
        self.assertFlagged(
            "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")

    def test_email_only_flagged(self):
        self.assertFlagged("Co-Authored-By: Claude <noreply@anthropic.com>")
        self.assertFlagged("Co-Authored-By: Claude<noreply@anthropic.com>")

    def test_model_only_flagged(self):
        self.assertFlagged("Co-Authored-By: Claude Opus 5")
        self.assertFlagged("Co-Authored-By: Claude Code")

    def test_key_case_and_spacing_flagged(self):
        # Git reads trailer keys case-insensitively; the canonical form
        # is still the one spelling.
        self.assertFlagged("Co-authored-by: Claude Sonnet 5")
        self.assertFlagged("co-authored-by: Claude")
        self.assertFlagged("Co-Authored-By:  Claude")

    def test_other_agents_pass(self):
        for line in ("Co-Authored-By: ZCode", "Co-Authored-By: opencode",
                     "Co-Authored-By: A Person <user@example.com>"):
            self.assertPasses(line)

    def test_a_person_named_claude_passes(self):
        self.assertPasses("Co-Authored-By: Claude Debussy <claude@example.com>")
        for line in ("Co-Authored-By: Claude Debussy",
                     "Co-Authored-By: Claude Debussy <noreply@anthropic.com>",
                     "Co-Authored-By: Claude Opus <me@example.com>",
                     "Co-Authored-By: Claude Newname 7 <me@example.com>",
                     "Co-Authored-By: Claude Code <me@example.com>",
                     "Co-Authored-By: Claude <me@example.com>"):
            self.assertFlagged(line)

    def test_claude_prefix_of_another_name_passes(self):
        # `Claude` must be a whole word: another agent whose name merely
        # starts with it is not this convention's business.
        self.assertPasses("Co-Authored-By: ClaudeBot")

    def test_prose_mention_passes(self):
        # Only a trailer-shaped line counts, not the string in a body.
        self.assertPasses("The hook rewrites Co-Authored-By: Claude Opus 5 "
                          "lines.")
        self.assertPasses("  Co-Authored-By: Claude Opus 5")

    def commit(self, message):
        self.git("commit", "-q", "--allow-empty", "-m", message)

    def test_a_range(self):
        """A wrong trailer before the range is not counted."""
        self.commit("old\n\nCo-Authored-By: Claude Opus 5 <user@example.com>")
        self.git("branch", "base")
        self.assertEqual(self.run_check("base..main")[0], 0)
        self.commit("good\n\nCo-Authored-By: Claude")
        status, said = self.run_check("base..main")
        self.assertEqual(status, 0)
        self.assertIn("1 commit(s)", said)
        self.commit("bad one\n\nCo-Authored-By: Claude Opus 5 <user@example.com>")
        status, said = self.run_check("base..main")
        self.assertEqual(status, 1)
        self.assertIn(self.git("rev-parse", "HEAD")[:12], said)
        self.assertIn("bad one", said)
        self.assertNotIn("good", said)
        self.assertEqual(self.run_check("main")[0], 1)

    def test_wrong_use(self):
        self.commit("one")
        self.assertEqual(self.run_check("absent..main")[0], 2)
        self.assertEqual(self.run_check()[0], 2)


class PortalRefsTest(CheckCase):
    config = '[checks]\nnames = ["portal-refs"]\n'
    file = "portal_refs.py"

    def setUp(self):
        super().setUp()
        self.write("AGENTS.md", "# Mine\n\n## Before `push`, run it!\n\n## Twice\n\n## Twice\n"
                   "\n```md\n## In code\n```\n")

    def test_links_that_lead_to_a_heading(self):
        self.write("docs/a.md", "[a](../AGENTS.md#before-push-run-it) [b](../AGENTS.md#twice-1)\n"
                   "[c](../other.md#no) [d](https://x.test/AGENTS.md#no) `[e](../AGENTS.md#no)`\n"
                   "```md\n[f](../AGENTS.md#no)\n```\n[g](../AGENTS.md#no) portal-refs: allow\n")
        self.assertEqual(self.run_check(), (0, "portal_refs ok\n"))

    def test_the_other_forms_of_an_anchor(self):
        self.write("AGENTS.md", "Under\n-----\n\n## The _big_ rule\n\n## Tom &amp; co\n\n"
                   "<a name='single'></a>\n<h2 id=\"html\">x</h2>\n\n- ### In a list\n\n"
                   "<!--\n## Hidden\n-->\n")
        self.write("docs/a.md", "".join(f"[a](/AGENTS.md#{anchor})\n" for anchor in (
            "under", "the-big-rule", "tom--co", "single", "html", "in-a-list")))
        self.assertEqual(self.run_check(), (0, "portal_refs ok\n"))
        self.write("AGENTS.md", "## `__init__` method\n## The `<name>` option\n## Use a < b and c > d\n"
                   "```\n<!--\n```\n## After\n<!-- one line -->\n"
                   "## Contents <!-- omit in toc -->\n## _the `x` option_\n## __Use `foo`__\n"
                   "<!-- x --><a id=\"kept\"></a>\n\n    <!--\n\n## Last\n")
        self.write("docs/a.md", "[a](/AGENTS.md#__init__-method) [b](/AGENTS.md#the-name-option) "
                   "[c](/AGENTS.md#use-a--b-and-c--d) [d](/AGENTS.md#after)\n[^1]: #42 fixed it\n"
                   "[e](/AGENTS.md#contents-) [f](/AGENTS.md#the-x-option) "
                   "[g](/AGENTS.md#use-foo) [h](/AGENTS.md#kept) [i](/AGENTS.md#last)\n")
        self.assertEqual(self.run_check(), (0, "portal_refs ok\n"))
        self.write("docs/b.md", "[x][r]\n\n[r]: ../AGENTS.md#hidden\n")
        status, said = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("docs/b.md:3", said)

    def test_a_link_to_a_heading_that_is_gone(self):
        self.write("docs/a.md", "[a](../AGENTS.md#in-code)\n")
        self.write("docs/b.md", "[b](../AGENTS.md#gone)\n")
        status, said = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("docs/a.md:1: AGENTS.md has no heading with the anchor #in-code", said)
        self.assertIn("docs/b.md:1", said)

    def test_a_dropped_rule(self):
        self.write("docs/a.md", "See `style.dates` and `style.names`.\n")
        config = self.repo / ".helen/config.toml"
        config.write_text(config.read_text() + '[portals.style]\ndrop = ["dates"]\n')
        status, said = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("docs/a.md:1: the rule style.dates is dropped", said)
        self.assertNotIn("style.names", said)


class StepRefsTest(CheckCase):
    config = '[checks]\nnames = ["step-refs"]\n[checks.step-refs]\nexclude = ["vendor/"]\n'
    file = "step_refs.py"

    def setUp(self):
        super().setUp()
        self.skill("ship", "1. **Fetch.**\n2. **Push**, and\n   open the pull request.\n")
        self.skill("deploy", "## 0. Look\n\n1. An item.\n9. An item.\n\n### 5. The port\n")

    def skill(self, name, body):
        self.write(f".agents/skills/{name}/SKILL.md", f"---\nname: {name}\n---\n\n{body}")

    def finds(self, text, name="AGENTS.md"):
        """The problems in a file with this text, without the line of the summary."""
        path = self.write(name, text)
        status, said = self.run_check()
        path.unlink()
        self.git("rm", "-q", "--cached", name)
        lines = said.splitlines()
        self.assertEqual(status, int(len(lines) > 1), said)
        return lines[:-1]

    def test_a_step_that_exists(self):
        self.assertEqual(self.finds(
            "See `ship` step 1, skill `ship`, step 2, and step 0 of `deploy`.\n"
            'Then step 5 of skill `deploy`, `deploy` step 5 "port", and\n'
            '`ship` step 2 "pull request".\n'), [])

    def test_a_step_that_does_not_exist(self):
        for text in ("See `ship` step 3.", "See skill `ship`, step 3.", "Step 3 of `ship`.",
                     "Do step 3 of skill `ship`.", "See `ship`\nstep 3.", "`deploy` step 9"):
            found = self.finds(text + "\n")
            self.assertEqual(len(found), 1, text)
            self.assertIn("AGENTS.md:1: ", found[0])
        self.assertIn("Its steps: 0, 5", found[0])

    def test_several_steps(self):
        for text in ("`ship` steps 1 and 2", "`ship`, steps 1-2", "steps 1, 2 of `ship`",
                     "`deploy` steps 0 to 5"):
            self.assertEqual(self.finds(text + "\n"), [], text)
        for text in ("`ship` steps 1 and 3", "`ship` steps 1-3", "steps 1, 2 and 3 of `ship`",
                     "`ship` steps 3 or 1"):
            found, = self.finds(text + "\n")
            self.assertIn("no step 3", found)

    def test_code_blocks(self):
        wrong = "See `ship` step 3.\n"
        for text, count in ((f"```\n{wrong}```\n", 0), (f"````\n```\n{wrong}````\n", 0),
                            (f"```\nx\n```\n{wrong}", 1),
                            (f"```make``` runs.\n\n{wrong}", 1)):
            with self.subTest(text):
                self.assertEqual(len(self.finds(text)), count)

    def test_a_name_with_markup(self):
        for text in ("**`ship`** step {}", "[`ship`](../a/SKILL.md) step {}",
                     "[`ship`](../a/SKILL.md), step {}", "step {} of [`ship`](../a/SKILL.md)",
                     "step {} of **`ship`**"):
            self.assertEqual(self.finds(text.format(1) + "\n"), [], text)
            self.assertEqual(len(self.finds(text.format(9) + "\n")), 1, text)

    def test_headings_that_say_step(self):
        self.skill("look", "## Step 1: Look\n\nx\n\n## Step 2 - Do\n\n1. An item.\n")
        self.assertEqual(self.finds('`look` step 2 "do"\n'), [])
        self.assertEqual(len(self.finds("`look` step 3\n")), 1)

    def test_a_number_that_means_another_step_now(self):
        found, = self.finds('See `ship` step 1 "push".\n')
        self.assertIn("does not have the words push", found)

    def test_a_skill_that_gets_other_steps(self):
        self.write("wiki/page.md", "Follow `ship` step 2.\n")
        self.assertEqual(self.run_check()[0], 0)
        self.skill("ship", "1. **Do everything.**\n")
        status, said = self.run_check()
        self.assertEqual(status, 1)
        self.assertIn("wiki/page.md:1: `ship` has no step 2", said)

    def test_a_skill_that_is_a_link_to_a_copy(self):
        self.write(".helen/skills/remote/far/SKILL.md", "1. One, not as `ship` step 9.\n")
        (self.repo / ".agents/skills/far").symlink_to("../../.helen/skills/remote/far")
        # A compiled skill has the steps of helen's skill, and not those of its extension.
        self.write(".helen/skills/compiled/near/SKILL.md",
                   "1. One, not as `ship` step 9.\n2. Two.\n\n"
                   '<!-- block:near.here source="x" -->\n\n## 1. Before\n\n## 7. After\n')
        (self.repo / ".agents/skills/near").symlink_to("../../.helen/skills/compiled/near")
        self.assertEqual(self.finds("`far` step 1\n"), [])
        self.assertEqual(len(self.finds("`far` step 2\n")), 1)
        self.assertEqual(self.finds("`near` step 2\n"), [])
        self.assertEqual(len(self.finds("`near` step 7\n")), 1)

    def test_an_extension(self):
        name = ".helen/skills/extensions/ship.md"
        self.assertEqual(self.finds("- **Step 2:** run it.\n", name), [])
        self.assertEqual(len(self.finds("- **Step 7:** run it.\n", name)), 1)
        # It can have steps of its own, and name a step of another skill.
        self.assertEqual(self.finds("Go to step 3.\n\n3. Mine. See `deploy` step 5.\n",
                                    name), [])
        self.assertEqual(self.finds("Step 7\n", ".helen/skills/extensions/gone.md"), [])
        # A step of something else, and of the skill in words.
        self.assertEqual(self.finds("In CI, step 8 of the workflow fails.\n", name), [])
        self.assertEqual(len(self.finds("Step 8 of the shared skill.\n", name)), 1)

    def test_what_is_not_a_reference(self):
        self.assertEqual(self.finds(
            "Step 9, `just` step 9, steps 9.\n\n```\n`ship` step 9\n```\n"
            "`ship` step 9 <!-- step-refs: allow -->\n"), [])
        self.assertEqual(self.finds("`ship` step 9\n", "vendor/page.md"), [])

    def test_the_docs_of_helen(self):
        self.script.REPO, self.script.SKILLS = ROOT, ROOT / ".agents/skills"
        self.assertEqual(list(self.script.problems()), [])

    def test_wrong_use(self):
        self.assertEqual(self.run_check("update")[0], 2)

    def test_outside_a_git_repository(self):
        shutil.rmtree(self.repo / ".git")
        status, said = self.run_check()
        self.assertEqual(status, 2)
        self.assertIn("git ls-files failed", said)


if __name__ == "__main__":
    unittest.main()
