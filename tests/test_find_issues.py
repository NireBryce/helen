"""propose-issue's find_issues.py, with a stand-in for GitHub."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / "plugins/agent-workflow/skills/propose-issue"
          / "scripts/find_issues.py")
# Answers each search from a file named by its kind, and logs the query.
FAKE_GH = """#!/usr/bin/env python3
import sys
from pathlib import Path
here = Path(__file__).parent
query = next(word for word in sys.argv if word.startswith("q="))
with (here / "log").open("a") as log:
    log.write(" ".join(sys.argv[1:4]) + " " + query + "\\n")
answer = here / ("issue" if "is:issue" in query else "pull")
if not answer.exists():
    sys.exit("gh: HTTP 403")
print(answer.read_text())
"""


class FindIssuesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(os.path.realpath(temporary.name))
        (self.base / "gh").write_text(FAKE_GH)
        (self.base / "gh").chmod(0o755)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        subprocess.run(["git", "-C", str(self.repo), "remote", "add", "origin",
                        "https://github.com/me/mine.git"], check=True)
        self.answer("issue")
        self.answer("pull")

    def answer(self, kind, *items, **more):
        (self.base / kind).write_text(json.dumps({**more, "items": [
            {"state": state, "title": title,
             "html_url": f"https://github.com/me/mine/issues/{number}"}
            for number, state, title in items]}))

    def find(self, *args):
        environment = dict(os.environ)
        environment["PATH"] = f"{self.base}{os.pathsep}{environment['PATH']}"
        return subprocess.run(
            ["python3", str(SCRIPT), "--repo", str(self.repo), *args],
            capture_output=True, text=True, env=environment)

    def test_issues_in_any_state_and_open_pull_requests(self):
        self.answer("issue", (3, "closed", "Jam again"))
        self.answer("pull", (5, "open", "Fix the jam"))
        result = self.find("jam", "widget")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("  closed https://github.com/me/mine/issues/3 Jam again\n",
                      result.stdout)
        self.assertIn("Fix the jam", result.stdout)
        self.assertEqual((self.base / "log").read_text(),
                         "api -X GET q=repo:me/mine is:issue jam widget\n"
                         "api -X GET q=repo:me/mine is:pull-request is:open "
                         "jam widget\n")

    def test_a_title_is_shown_as_a_person_sees_it(self):
        self.answer("issue", (3, "open", "Jam\u202e \x1b[31m\uff52ed\u200b\n== x"))
        self.assertIn("issues/3 Jam red == x\n", self.find("jam").stdout)

    def test_nothing_found(self):
        result = self.find("jam")
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("NOT FULLY", result.stdout)

    def test_a_failed_search_is_not_nothing_found(self):
        (self.base / "pull").unlink()
        result = self.find("jam")
        self.assertEqual(result.returncode, 3)
        self.assertIn("NOT FULLY SEARCHED: gh: HTTP 403", result.stdout)
        (self.base / "pull").write_text('{"message": "no"}')
        self.assertEqual(self.find("jam").returncode, 3)

    def test_a_search_that_was_cut_short_says_so(self):
        self.answer("issue", incomplete_results=True)
        self.assertEqual(self.find("jam").returncode, 3)
        self.answer("issue", (3, "open", "Jam"), total_count=140)
        self.assertIn("NOT FULLY SEARCHED: 1 of 140 results",
                      self.find("jam").stdout)

    def test_the_repository_from_the_settings(self):
        (self.repo / ".helen").mkdir()
        (self.repo / ".helen/config.toml").write_text(
            '[propose-issue]\nrepo = "me/other"\n')
        self.find("jam")
        self.assertIn("repo:me/other ", (self.base / "log").read_text())

    def test_refusals(self):
        self.assertEqual(self.find().returncode, 2)
        self.assertEqual(self.find(" ").returncode, 2)
        self.assertEqual(self.find("--repo", str(self.base), "x").returncode, 1)

    def test_it_writes_nothing_beside_itself(self):
        before = sorted(SCRIPT.parent.iterdir())
        self.find("jam")
        self.assertEqual(sorted(SCRIPT.parent.iterdir()), before)


if __name__ == "__main__":
    unittest.main()
