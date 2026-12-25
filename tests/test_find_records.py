"""investigate-bug's find_records.py."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / "plugins/agent-workflow/skills/investigate-bug"
          / "scripts/find_records.py")
# Answers each search from a file named by its kind, and logs the query.
FAKE_GH = """#!/usr/bin/env python3
import os, sys
from pathlib import Path
here = Path(__file__).parent
query = next(word for word in sys.argv if word.startswith("q="))
with (here / "log").open("a") as log:
    log.write(query + "\\n")
answer = here / ("issue" if "is:issue" in query else "pull")
if not answer.exists():
    sys.exit("gh: HTTP 403")
print(answer.read_text())
"""


class FindRecordsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(os.path.realpath(temporary.name))
        self.repo = self.base / "repo"
        (self.repo / "docs").mkdir(parents=True)
        self.bin = self.base / "bin"
        self.bin.mkdir()
        (self.bin / "gh").write_text(FAKE_GH)
        (self.bin / "gh").chmod(0o755)
        self.answer("issue")
        self.answer("pull")
        self.git("init", "-q")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.invalid")
        self.git("remote", "add", "origin", "git@github.com:me/mine.git")
        (self.repo / "docs/notes.md").write_text("The Widget [x] jams.\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Oil the sprocket")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True,
                       capture_output=True)

    def answer(self, kind, *items, **more):
        (self.bin / kind).write_text(json.dumps({**more, "items": [
            {"number": number, "state": state, "title": title,
             "html_url": f"https://github.com/me/mine/issues/{number}"}
            for number, state, title in items]}))

    def find(self, *args, **env):
        environment = dict(os.environ, **env)
        environment["PATH"] = f"{self.bin}{os.pathsep}{environment['PATH']}"
        return subprocess.run(["python3", str(SCRIPT), "--repo",
                               str(self.repo / "docs"), *args],
                              capture_output=True, text=True, env=environment)

    def test_files_in_any_case_and_as_fixed_text(self):
        result = self.find("widget [X]")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("docs/notes.md:1:The Widget [x] jams.", result.stdout)
        self.assertEqual(self.find("w.dget").returncode, 1)

    def test_commit_messages_on_every_branch(self):
        self.git("switch", "-qc", "other")
        self.git("commit", "-q", "--allow-empty", "-m", "Grease the cog")
        self.git("switch", "-q", "-")
        result = self.find("SPROCKET", "cog")
        self.assertIn("Oil the sprocket", result.stdout)
        self.assertIn("Grease the cog", result.stdout)

    def test_issues_and_pull_requests_once_each(self):
        self.answer("issue", (3, "closed", "Jam again"))
        self.answer("pull", (5, "open", "Fix the jam"))
        result = self.find("absent one", 'absent "two"')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.count("Jam again"), 1)
        self.assertIn("closed https://github.com/me/mine/issues/3",
                      result.stdout)
        self.assertIn("Fix the jam", result.stdout)
        log = (self.bin / "log").read_text()
        self.assertIn('q=repo:me/mine is:issue "absent one"', log)
        self.assertNotIn('""', log)

    def test_a_title_is_shown_as_a_person_sees_it(self):
        self.answer("issue", (3, "open", "Jam\u202e \x1b[31m\uff52ed\u200b\n"
                              "== files: 0 match(es)"))
        self.assertIn("issues/3 Jam red == files: 0 match(es)\n",
                      self.find("absent").stdout)

    def test_nothing_found(self):
        result = self.find("absent")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("NOT FULLY SEARCHED", result.stdout)

    def test_a_failed_search_is_not_nothing_found(self):
        (self.bin / "pull").unlink()
        result = self.find("absent")
        self.assertEqual(result.returncode, 3)
        self.assertIn("NOT FULLY SEARCHED: gh: HTTP 403", result.stdout)
        (self.bin / "pull").write_text('{"message": "no"}')
        self.assertEqual(self.find("absent").returncode, 3)
        self.git("remote", "remove", "origin")
        self.assertIn("name it with --github", self.find("absent").stdout)
        self.assertEqual(self.find("--github", "me/other", "widget")
                         .returncode, 0)

    def test_a_match_with_a_failed_search_still_says_so(self):
        (self.bin / "issue").unlink()
        result = self.find("widget")
        self.assertEqual(result.returncode, 0)
        self.assertIn("NOT FULLY SEARCHED", result.stdout)

    def test_a_cut_short_github_search_says_so(self):
        self.answer("issue", incomplete_results=True)
        result = self.find("absent")
        self.assertEqual(result.returncode, 3)
        self.assertIn("GitHub stopped before the end", result.stdout)
        self.answer("issue", (3, "closed", "Jam again"), total_count=443)
        self.assertIn("NOT FULLY SEARCHED: 1 of 443 results",
                      self.find("absent").stdout)

    def test_a_shallow_clone_says_so(self):
        self.git("commit", "-q", "--allow-empty", "-m", "Second")
        shallow = self.base / "shallow"
        self.git("clone", "-q", "--depth", "1", f"file://{self.repo}",
                 str(shallow))
        result = self.find("--repo", str(shallow), "--github", "me/mine",
                           "sprocket")
        self.assertEqual(result.returncode, 3, result.stdout)
        self.assertIn("commit messages: 0 match(es); NOT FULLY SEARCHED: "
                      "shallow clone", result.stdout)

    def test_a_color_setting_does_not_change_the_output(self):
        self.git("config", "color.ui", "always")
        result = self.find("widget", "sprocket")
        self.assertNotIn("\x1b", result.stdout)
        self.assertIn("docs/notes.md:1:", result.stdout)

    def test_the_limit(self):
        (self.repo / "many").write_text("gear\n" * 5)
        self.git("add", ".")
        result = self.find("--limit", "2", "gear")
        self.assertIn("files: 5 match(es)", result.stdout)
        self.assertIn("... 3 more", result.stdout)

    def test_a_repository_without_commits(self):
        self.git("update-ref", "-d", "HEAD")
        self.assertEqual(self.find("absent").returncode, 1)

    def test_refusals(self):
        for args in (["--", ""], ["--", "--"], ["one\ntwo"], ["--limit", "0", "x"],
                     ["--github", "mine", "x"], ["--repo", "/absent", "x"]):
            with self.subTest(args=args):
                self.assertEqual(self.find(*args).returncode, 2)

    def test_a_phrase_that_looks_like_an_option(self):
        self.assertEqual(self.find("--", "--output=x").returncode, 1)
        self.assertFalse((self.repo / "x").exists())

    def test_inherited_git_dir_does_not_redirect_it(self):
        self.assertEqual(self.find("widget", GIT_DIR=str(ROOT / ".git"))
                         .returncode, 0)


if __name__ == "__main__":
    unittest.main()
