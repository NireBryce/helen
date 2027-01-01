"""git-archaeology's find_change.py, on a history built here."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / ".agents/skills/git-archaeology"
          / "scripts/find_change.py")
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.environ["GIT_CONFIG_GLOBAL"], GIT_CONFIG_NOSYSTEM="1",
           GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
TEXT = "limit = 7"
WITH = f"one\n{TEXT}\nthree\nfour\nfive\nsix\n"
WITHOUT = "one\nthree\nfour\nfive\nsix\n"


class FindChangeTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(os.path.realpath(temporary.name))
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.day = 0
        self.git("init", "-q", "-b", "main")

    def git(self, *args, check=True):
        dates = {"GIT_AUTHOR_DATE": f"2026-01-{self.day + 1:02}T12:00:00Z",
                 "GIT_COMMITTER_DATE": f"2026-02-{self.day + 1:02}T12:00:00Z"}
        return subprocess.run(["git", *args], cwd=self.repo, check=check,
                              env={**ENV, **dates}, capture_output=True,
                              text=True).stdout.strip()

    def commit(self, subject, **files):
        for name, text in files.items():
            path = self.repo / name.replace("__", "/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.day += 1
        self.git("add", "-A")
        self.git("commit", "-qm", subject)

    def find(self, text=TEXT, repo=None, env=ENV):
        return subprocess.run(["python3", str(SCRIPT), "--repo",
                               str(repo or self.repo), text], env=env,
                              capture_output=True, text=True)

    def rows(self, **kwargs):
        """Each line without its hash."""
        result = self.find(**kwargs)
        self.assertEqual(result.returncode, 0, result.stderr)
        return [line.split(" ", 1)[1] for line in result.stdout.splitlines()]

    def test_finds_a_removal_from_before_two_renames(self):
        self.commit("add it", old__conf=WITH)
        self.commit("remove it", old__conf=WITHOUT)
        self.git("mv", "old", "new")
        self.commit("rename the directory")
        self.git("mv", "new/conf", "new/settings")
        self.commit("rename the file")
        # what the script exists for: the current path knows nothing of it
        self.assertEqual(self.git("log", "--format=%s", f"-S{TEXT}", "--",
                                  "new/settings"), "")
        self.assertEqual(self.rows(), [
            "2026-02-03 removed  old/conf (-1)  remove it",
            "2026-02-02 added  old/conf (+1)  add it"])

    def test_a_rename_alone_is_not_a_change(self):
        self.commit("add it", old__conf=WITH)
        self.git("mv", "old", "new")
        self.commit("rename the directory")
        self.assertEqual(len(self.rows()), 1)

    def test_a_move_between_files_names_both(self):
        self.commit("add it", conf=WITH, other="x\n")
        self.commit("move it", conf=WITHOUT, other=f"x\n{TEXT}\n")
        self.assertEqual(self.rows()[0],
                         "2026-02-03 removed+added  conf (-1), other (+1)  move it")

    def test_a_deleted_file_is_named(self):
        self.commit("add it", conf=WITH)
        self.git("rm", "-q", "conf")
        self.commit("delete the file")
        self.assertEqual(self.rows()[0],
                         "2026-02-03 removed  conf (-1)  delete the file")

    def test_a_line_that_looks_like_a_diff_header(self):
        self.commit("add it", conf=f"-- {TEXT}\n++ {TEXT}\n")
        self.commit("remove it", conf="x\n")
        self.assertEqual(self.rows()[0],
                         "2026-02-03 removed  conf (-2)  remove it")

    def test_a_line_with_a_character_that_can_end_a_line_elsewhere(self):
        # Python also ends a line at these. git does so only at a newline.
        for number, character in enumerate("\f\v\r\x1c\x85\u2028"):
            with self.subTest(character=repr(character)):
                text = f"needle {number}"
                (self.repo / "file").write_bytes(
                    f"a{character}{text}\n".encode())
                self.day += 1
                self.git("add", "-A")
                self.git("commit", "-qm", f"add {number}")
                self.assertEqual(self.rows(text=text), [
                    f"2026-02-{self.day + 1:02} added  file (+1)  add {number}"])

    def test_another_branch_is_searched(self):
        self.commit("start", conf="x\n")
        self.git("switch", "-qc", "topic")
        self.commit("on a branch", conf=WITH)
        self.git("switch", "-q", "main")
        self.assertEqual(len(self.rows()), 1)

    def test_a_merge_counts_only_when_it_changed_the_text_itself(self):
        self.commit("start", conf="x\n")
        self.git("switch", "-qc", "side")
        self.commit("side", conf="side\n", extra=WITH)
        self.git("switch", "-q", "main")
        self.commit("main", conf="main\n")
        self.git("merge", "-q", "side", check=False)
        self.commit("merge", conf="resolved by hand\n")
        self.assertEqual([row.split("  ")[-1] for row in self.rows()],
                         ["side"])
        self.assertEqual(self.rows(text="resolved by hand"),
                         ["2026-02-05 added  conf (+1)  merge"])

    def test_a_shallow_clone_says_so(self):
        self.commit("add it", conf=WITH, kept="kept line\n")
        self.commit("remove it", conf=WITHOUT)
        self.commit("later", later="x\n")
        clone = self.tmp / "clone"
        subprocess.run(["git", "clone", "-q", "--depth", "1",
                        f"file://{self.repo}", str(clone)], check=True,
                       env=ENV)
        result = self.find(repo=clone)
        self.assertEqual(result.returncode, 3)
        self.assertIn("this clone is shallow", result.stderr)
        self.assertIn("in the history this clone has", result.stderr)
        result = self.find(text="kept line", repo=clone)
        self.assertIn("history starts here  kept (+1)  later", result.stdout)
        self.assertIn("this clone is shallow", result.stderr)

    def test_a_file_whose_changes_git_does_not_show(self):
        self.commit("start", **{".gitattributes": "conf -diff\n"})
        self.commit("add it", conf=WITH)
        self.assertEqual([row.split("  ")[0] for row in self.rows()],
                         ["2026-02-03 added"])

    def test_nothing_found_and_refusals(self):
        self.commit("start", conf="x\n")
        result = self.find(text="never there")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr,
                         "no commit added or removed that text\n")
        self.assertIn("refusing", self.find(text="a\nb").stderr)
        self.assertIn("refusing", self.find(text=" ").stderr)
        self.assertIn("not in a git repository",
                      self.find(repo=self.tmp).stderr)

    def test_text_that_starts_like_an_option_and_an_inherited_git_dir(self):
        self.commit("add it", conf="--all things\n")
        row = "2026-02-02 added  conf (+1)  add it"
        result = subprocess.run(
            ["python3", str(SCRIPT), "--repo", str(self.repo), "--",
             "--all things"], capture_output=True, text=True,
            env=dict(ENV, GIT_DIR=str(ROOT / ".git")))
        self.assertIn(row, result.stdout, result.stderr)


if __name__ == "__main__":
    unittest.main()
