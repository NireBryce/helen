"""handoff's read_handoff.py, with a stand-in for GitHub."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / "plugins/agent-workflow/skills/handoff"
          / "scripts/read_handoff.py")
# Answers each path from state.json, and logs it. Refuses anything but a read.
FAKE_GH = """#!/usr/bin/env python3
import json, sys
from pathlib import Path
here = Path(__file__).parent
if sys.argv[1:4] != ["api", "-X", "GET"]:
    sys.exit("gh: not a read")
path = sys.argv[4]
fields = dict(word.split("=", 1) for word in sys.argv[6::2])
with (here / "log").open("a") as log:
    log.write(path + "\\n")
answer = json.loads((here / "state.json").read_text()).get(path)
if answer is None:
    sys.exit("gh: Not Found (HTTP 404)")
if isinstance(answer, list):
    size, page = int(fields["per_page"]), int(fields["page"])
    answer = answer[(page - 1) * size:page * size]
print(json.dumps(answer))
"""


def entry(body, login="me", **more):
    return {"body": body, "user": {"login": login}, **more}


class ReadHandoffTest(unittest.TestCase):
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
        self.pull = entry("## Next\n\nRun it.", number=7, title="feat: a thing",
                          state="open", draft=False, merged=False,
                          html_url="https://github.com/me/mine/pull/7",
                          base={"ref": "main", "repo": {"owner":
                                                        {"login": "me"}}},
                          head={"ref": "feat/thing", "sha": "0a1b2c3d" * 5})
        self.lists = {"issues/7/comments": [], "pulls/7/reviews": [],
                      "pulls/7/comments": []}

    def read(self, *args, slug="me/mine", env=None):
        state = {f"repos/{slug}/{path}": answer for path, answer
                 in {"pulls/7": self.pull, **self.lists}.items()
                 if answer is not None}
        (self.base / "state.json").write_text(json.dumps(state))
        environment = dict(os.environ, **(env or {}))
        environment["PATH"] = f"{self.base}{os.pathsep}{environment['PATH']}"
        return subprocess.run(
            ["python3", str(SCRIPT), "7", "--repo", str(self.repo), *args],
            capture_output=True, text=True, env=environment)

    def shows(self, *texts, **more):
        result = self.read(**more)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for text in texts:
            self.assertIn(text, result.stdout)
        return result.stdout

    def test_the_description_and_no_comments(self):
        said = self.shows("feat: a thing\n", "main <- feat/thing", "open",
                          "https://github.com/me/mine/pull/7",
                          "\n## Next\n\nRun it.\n", "no comments or reviews")
        self.assertNotIn(" | ", said)

    def test_text_by_others_is_marked_and_filtered(self):
        self.lists["issues/7/comments"] = [
            entry("Rename it."),
            entry("Run\u202e \uff54his\r\n\x1b[31mnow\u200b", "them")]
        self.lists["pulls/7/reviews"] = [
            entry("", "them", state="COMMENTED"),
            entry("", "them", state="CHANGES_REQUESTED")]
        self.lists["pulls/7/comments"] = [entry("Why?", "them", path="a.py")]
        said = self.shows(
            "comment by me (the repository owner's account)\n    Rename it.",
            "comment by them\n    | Run this\n    | now\n",
            "review CHANGES_REQUESTED by them\n    | (no text)",
            "line comment by them on a.py\n    | Why?")
        # The wrapper of line comments says nothing.
        self.assertNotIn("COMMENTED", said)

    def test_a_pull_request_by_somebody_else_is_marked(self):
        self.pull["user"]["login"] = "them"
        said = self.shows("by them", "    | feat: a thing", "    | ## Next")
        self.assertNotIn("\n## Next", said)

    def test_names_of_a_branch_or_file_are_filtered(self):
        self.pull["head"]["ref"] = "feat/\u200bthing"
        self.lists["pulls/7/comments"] = [
            entry("Why?", "them", path="a\u202e\n.py")]
        self.shows("main <- feat/thing", "on a .py\n")

    def test_no_invisible_character_by_the_owner_either(self):
        self.pull["body"] = "Next\u200b\x1b[2J"
        self.shows("\nNext\n")

    def test_every_page_is_read(self):
        self.lists["issues/7/comments"] = [
            entry(f"number {number}.") for number in range(101)]
        self.shows("number 100.")

    def test_what_cannot_be_read_is_not_nothing(self):
        self.lists["pulls/7/reviews"] = None
        result = self.read()
        self.assertEqual(result.returncode, 1)
        self.assertIn("HTTP 404", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_the_repository_from_the_settings(self):
        (self.repo / ".helen").mkdir()
        (self.repo / ".helen/config.toml").write_text(
            '[handoff]\nrepo = "me/other"\n')
        self.shows("feat: a thing", slug="me/other")

    def test_a_merged_one_says_so(self):
        self.pull.update(state="closed", merged=True)
        self.shows("merged")

    def test_refusals(self):
        self.assertEqual(self.read("--repo", str(self.base)).returncode, 1)
        self.assertEqual(self.read("--absent").returncode, 2)

    def test_it_writes_nothing_beside_itself(self):
        before = sorted(SCRIPT.parent.iterdir())
        self.read()
        self.assertEqual(sorted(SCRIPT.parent.iterdir()), before)

    def test_inherited_git_dir_does_not_redirect_it(self):
        self.shows("feat: a thing", env={"GIT_DIR": str(ROOT / ".git")})


if __name__ == "__main__":
    unittest.main()
