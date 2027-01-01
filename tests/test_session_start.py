"""The hook `session-start`, as `helen.py hooks sync` writes it, against throwaway git
repositories. It needs bash, git and jq, and skips without them."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = all(map(shutil.which, ("bash", "git", "jq")))
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.environ["GIT_CONFIG_GLOBAL"], "GIT_CONFIG_NOSYSTEM": "1",
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t"}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, env=ENV,
                          capture_output=True, text=True).stdout.strip()


@unittest.skipUnless(TOOLS, "needs bash, git and jq")
class SessionStartTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(os.path.realpath(temporary.name))
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        (self.repo / ".helen").mkdir()
        (self.repo / ".helen/config.toml").write_text(
            'skills = []\n[hooks]\nscripts = ["session-start"]\n'
            '[hooks.session-start]\ntrunk = "dev"\n')
        subprocess.run([sys.executable, str(ROOT / "scripts/helen.py"), "hooks",
                        "sync", "--from", str(ROOT), "--repo", str(self.repo)],
                       check=True, capture_output=True)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "one")
        self.script = self.repo / ".agents/hooks/session-start.sh"

    def run_hook(self, cwd, env=ENV, source="startup"):
        result = subprocess.run(
            [str(self.script)], input=json.dumps({"cwd": str(cwd), "source": source}),
            env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return result.stdout

    def context(self, cwd=None, **kwargs):
        answer = json.loads(self.run_hook(cwd or self.repo, **kwargs))
        self.assertEqual(answer["hookSpecificOutput"]["hookEventName"], "SessionStart")
        return answer["hookSpecificOutput"]["additionalContext"]

    def test_the_state_of_the_repository(self):
        (self.repo / "new").write_text("x")
        said = self.context()
        for part in ("hostname: ", "branch: main", "is the main checkout",
                     "dirty paths (git status --porcelain): 1", "git worktree list:"):
            self.assertIn(part, said)
        # A repository with no git hooks has nothing to say about them.
        self.assertNotIn("core.hooksPath", said)

    def test_it_runs_when_a_session_starts(self):
        settings = json.loads((self.repo / ".claude/settings.json").read_text())
        group, = settings["hooks"]["SessionStart"]
        self.assertNotIn("matcher", group)

    def test_a_linked_worktree(self):
        git(self.repo, "worktree", "add", "-q", "-b", "side", str(self.tmp / "side"))
        said = self.context(self.tmp / "side")
        self.assertIn("branch: side", said)
        self.assertIn("is a LINKED worktree", said)

    def test_a_detached_head(self):
        git(self.repo, "checkout", "-q", "--detach")
        self.assertIn("branch: (detached at ", self.context())

    def test_the_git_hooks_of_the_repository_are_turned_on(self):
        (self.repo / ".githooks").mkdir()
        self.assertIn("set it to .githooks just now", self.context())
        self.assertEqual(git(self.repo, "config", "core.hooksPath"), ".githooks")
        said = self.context()
        self.assertIn("core.hooksPath: .githooks (", said)
        self.assertNotIn("just now", said)

    def test_another_hooks_path_stays(self):
        (self.repo / ".githooks").mkdir()
        (self.tmp / "other").mkdir()
        git(self.repo, "config", "core.hooksPath", str(self.tmp / "other"))
        self.assertIn("left alone", self.context())
        self.assertEqual(git(self.repo, "config", "core.hooksPath"),
                         str(self.tmp / "other"))

    def test_a_hooks_path_that_does_not_exist(self):
        git(self.repo, "config", "core.hooksPath", str(self.tmp / "gone"))
        self.assertIn("does not exist, so no git hook runs", self.context())

    def test_an_absolute_path_to_the_same_hooks(self):
        (self.repo / ".githooks").mkdir()
        git(self.repo, "config", "core.hooksPath", str(self.repo / ".githooks"))
        self.assertNotIn("left alone", self.context())

    def test_behind_the_trunk(self):
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "two")
        git(self.repo, "update-ref", "refs/remotes/origin/dev", "HEAD")
        git(self.repo, "reset", "-q", "--hard", "HEAD~1")
        # Another branch is behind the trunk by design.
        self.assertNotIn("behind", self.context())
        git(self.repo, "switch", "-qc", "dev")
        self.assertIn("behind origin/dev: 1 commit(s)", self.context())

    def status_script(self, body):
        script = self.repo / ".helen/skills/remote/repo-status/scripts/repo_status.py"
        script.parent.mkdir(parents=True)
        script.write_text(body)

    def test_what_is_due(self):
        self.status_script("import sys\nprint('2 thing(s) due', *sys.argv[1:])\n")
        said = self.context()
        self.assertIn("2 thing(s) due", said)
        self.assertIn("--brief", said)

    def test_nothing_is_due(self):
        self.status_script("")
        self.assertNotIn("repo-status", self.context())

    def test_a_status_script_that_fails(self):
        self.status_script("raise SystemExit('refusing: x')\n")
        self.assertIn("repo-status failed", self.context())

    def test_outside_a_repository(self):
        self.assertIn("is not inside a git repository", self.context(self.tmp))

    def test_what_the_repository_adds(self):
        extra = self.repo / ".agents/hooks/session-start-extra"
        extra.write_text("#!/bin/sh\nread -r input\necho \"extra: $PWD\"\n"
                         "echo 'a `mark` $(x)'\necho \"$input\" | grep -o compact\n")
        self.assertIn("session-start-extra is not executable", self.context())
        extra.chmod(0o755)
        said = self.context(source="compact")
        self.assertIn(f"\nextra: {self.repo}\na `mark` $(x)\ncompact", said)

    def test_an_addition_that_fails(self):
        extra = self.repo / ".agents/hooks/session-start-extra"
        extra.write_text("#!/bin/sh\necho partly\necho no >&2\nexit 3\n")
        extra.chmod(0o755)
        said = self.context()
        self.assertIn("partly", said)
        self.assertIn("session-start-extra failed (exit 3)", said)
        self.assertIn("branch: main", said)

    def test_without_jq(self):
        tools = self.tmp / "tools"
        tools.mkdir()
        for tool in ("bash", "cat", "git", "grep", "sed", "env", "dirname", "hostname",
                     "uname", "realpath", "timeout"):
            if shutil.which(tool):
                (tools / tool).symlink_to(shutil.which(tool))
        said = self.run_hook(self.repo, env={**ENV, "PATH": str(tools),
                                             "CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertIn("branch: main", said)
        self.assertIn("jq not on PATH", said)


if __name__ == "__main__":
    unittest.main()
