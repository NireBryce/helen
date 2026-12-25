"""move-skill-to-helen's try_skill.py, with a stand-in for claude."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / ".agents/skills/move-skill-to-helen/scripts/try_skill.py"
FAKE_CLAUDE = """#!/usr/bin/env python3
import json, os, subprocess, sys, time
from pathlib import Path
here = Path(__file__).parent
email = subprocess.run(["git", "config", "--global", "user.email"],
                       capture_output=True, text=True).stdout.strip()
(here / "called").write_text(json.dumps(
    {"argv": sys.argv[1:], "cwd": os.getcwd(), "email": email,
     "path": os.environ["PATH"]}))
print((here / "transcript").read_text(), flush=True)
if (here / "hang").exists():
    time.sleep(30)
"""


def tool(name, **call):
    return {"type": "assistant", "session_id": "abc", "message": {"content": [
        {"type": "text", "text": "hm"},
        {"type": "tool_use", "name": name, "input": call}]}}


ANSWER = {"type": "result", "result": "Done.", "session_id": "abc"}


class TrySkillTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(os.path.realpath(temporary.name))
        self.repo = self.base / "repo"
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.bin = self.base / "bin"
        self.bin.mkdir()
        (self.bin / "claude").write_text(FAKE_CLAUDE)
        (self.bin / "claude").chmod(0o755)
        self.says(tool("Skill", skill="hellen:ship"), ANSWER)

    def says(self, *events):
        (self.bin / "transcript").write_text(
            "\n".join(json.dumps(event) for event in events))

    def attempt(self, *args, repo=None, skill="ship", temporary=None):
        return subprocess.run(
            ["python3", str(SCRIPT), "--skill", skill, "--repo",
             str(repo or self.repo), "--log", str(self.base / "log"), *args,
             "Land it."], capture_output=True, text=True,
            env=dict(os.environ, TMPDIR=str(temporary or tempfile.gettempdir()),
                     PATH=f"{self.bin}{os.pathsep}{os.environ['PATH']}"))

    def test_it_shows_the_calls_and_the_answer(self):
        result = self.attempt("--bin", str(self.base / "stand-ins"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for text in ('TOOL Skill {"skill": "hellen:ship"}', "ANSWER\nDone.",
                     "skill ship: loaded", "session: abc"):
            self.assertIn(text, result.stdout)
        called = json.loads((self.bin / "called").read_text())
        self.assertEqual(called["cwd"], str(ROOT))
        self.assertEqual(called["email"], "trial@example.invalid")
        self.assertTrue(called["path"].startswith(f"{self.base}/stand-ins"))
        self.assertIn("Land it.", called["argv"])
        self.assertIn("Done.", (self.base / "log").read_text())

    def test_whether_the_skill_was_loaded(self):
        self.says(tool("Skill", skill="use-a-worktree"), ANSWER)
        result = self.attempt()
        self.assertEqual(result.returncode, 1)
        self.assertIn("skill ship: NOT LOADED", result.stdout)
        self.says(tool("Read", file_path="/x/.agents/skills/ship/SKILL.md"),
                  ANSWER)
        self.assertEqual(self.attempt().returncode, 0)

    def test_a_later_message(self):
        self.says(ANSWER)
        self.assertEqual(self.attempt("--resume", "abc").returncode, 0)
        called = json.loads((self.bin / "called").read_text())
        self.assertEqual(called["argv"][-2:], ["--resume", "abc"])

    def test_the_tool_that_starts_subagents(self):
        for args, given in ((), False), (("--agents",), True):
            with self.subTest(args=args):
                self.assertEqual(self.attempt(*args).returncode, 0)
                argv = json.loads((self.bin / "called").read_text())["argv"]
                self.assertEqual("Agent" in argv, given)
                self.assertIn("Skill", argv)

    def test_the_last_answer_counts(self):
        # A session that waits for its subagents answers more than once.
        self.says(tool("Skill", skill="ship"), {**ANSWER, "result": "Waiting."},
                  tool("Bash", command="true"), ANSWER)
        result = self.attempt("--agents")
        self.assertEqual(result.returncode, 0)
        self.assertIn("ANSWER\nWaiting.", result.stdout)
        self.assertIn("ANSWER\nDone.", result.stdout)
        self.says(tool("Skill", skill="ship"), ANSWER,
                  {**ANSWER, "is_error": True})
        self.assertEqual(self.attempt("--agents").returncode, 1)

    def test_no_answer(self):
        self.says(tool("Skill", skill="ship"))
        self.assertEqual(self.attempt().returncode, 1)
        (self.bin / "hang").touch()
        result = self.attempt("--timeout", "1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("stopped after 1 seconds", result.stdout)
        self.assertIn("TOOL Skill", result.stdout)

    def test_a_remote_that_can_be_real_is_refused(self):
        remote = ["git", "-C", str(self.repo), "config", "remote.origin.url"]
        for url in ("https://github.com/me/mine.git", "git@github.com:me/mine",
                    "https://gitlab.com/example/app", "ssh://host/app",
                    "https://example.evil.org/app", "https://notexample.com/a"):
            with self.subTest(url=url):
                subprocess.run([*remote, url], check=True)
                result = self.attempt()
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertIn("can be real", result.stderr)
                self.assertFalse((self.bin / "called").exists())
        for url in ("https://github.com/example/app.git",
                    "git@github.com:example/app", "https://git.example.com/a",
                    "https://host.example/a", str(self.bin), "../bin"):
            with self.subTest(url=url):
                subprocess.run([*remote, url], check=True)
                result = self.attempt()
                self.assertEqual(result.returncode, 0, result.stderr)

    def outside(self):
        """(a repository that is not in the temporary directory, that one)"""
        real, temporary = self.base / "real", self.base / "tmp"
        temporary.mkdir()
        subprocess.run(["git", "init", "-q", str(real)], check=True)
        subprocess.run(["git", "-C", str(real), "-c", "user.name=t", "-c",
                        "user.email=t@example.invalid", "commit", "-qm", "x",
                        "--allow-empty"], check=True)
        return real, temporary

    def test_a_clone_of_a_repository_of_the_user_is_refused(self):
        real, temporary = self.outside()
        clone = temporary / "clone"
        subprocess.run(["git", "clone", "-q", str(real), str(clone)], check=True)
        for url in (str(real), "../../real"):
            with self.subTest(url=url):
                subprocess.run(["git", "-C", str(clone), "config",
                                "remote.origin.url", url], check=True)
                result = self.attempt(repo=clone, temporary=temporary)
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertIn(f"its remote {url} can be real", result.stderr)
        self.assertFalse((self.bin / "called").exists())

    def test_a_worktree_of_a_repository_of_the_user_is_refused(self):
        real, temporary = self.outside()
        subprocess.run(["git", "-C", str(real), "worktree", "add", "-q",
                        "--detach", str(temporary / "tree")], check=True)
        result = self.attempt(repo=temporary / "tree", temporary=temporary)
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn(f"its commits go to {real}/.git", result.stderr)
        self.assertFalse((self.bin / "called").exists())

    def test_a_push_address_counts_too(self):
        for key, url in (("url", "https://github.com/example/app"),
                         ("pushurl", "https://github.com/me/mine")):
            subprocess.run(["git", "-C", str(self.repo), "config",
                            f"remote.origin.{key}", url], check=True)
        self.assertEqual(self.attempt().returncode, 2)

    def test_directories_and_skills_that_are_refused(self):
        for repo, text in ((ROOT, "overlap"), ("/", "is not inside"),
                           (self.base / "absent", "not a directory"),
                           (tempfile.gettempdir(), "is not inside")):
            with self.subTest(repo=repo):
                result = self.attempt(repo=repo)
                self.assertEqual(result.returncode, 2)
                self.assertIn(text, result.stderr)
        self.assertIn("has no skill", self.attempt(skill="absent").stderr)
        self.assertFalse((self.bin / "called").exists())


if __name__ == "__main__":
    unittest.main()
