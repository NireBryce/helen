"""guard_check.py answers for a command what the hooks of a repository answer."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / ".agents/skills/guards-without-hooks/scripts/guard_check.py"
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.environ["GIT_CONFIG_GLOBAL"], "GIT_CONFIG_NOSYSTEM": "1"}


def answer(decision, reason="the reason"):
    return json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": decision,
        "permissionDecisionReason": reason}})


class RepoCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(os.path.realpath(temporary.name))
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c",
                        "user.email=t@t", *args], check=True, env=ENV, capture_output=True)

    def hook(self, name, body, folder=".agents/hooks"):
        """Write a hook, and return the entry that a settings file has for it."""
        path = self.repo / folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/usr/bin/env bash\ninput=$(cat)\n" + body + "\n")
        path.chmod(0o755)
        return f'"$CLAUDE_PROJECT_DIR/{folder}/{name}"'

    def settings(self, *groups):
        """Groups are (matcher, entry, ...). An entry is a command or a whole hook."""
        path = self.repo / ".claude/settings.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"hooks": {"PreToolUse": [
            {"matcher": matcher, "hooks": [
                entry if isinstance(entry, dict) else {"type": "command", "command": entry}
                for entry in entries]} for matcher, *entries in groups]}}))

    def check(self, command="ls", *options, cwd=None, env=ENV):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--repo", str(self.repo), *options, "--",
             command], capture_output=True, text=True, env=env, cwd=cwd or self.tmp)
        self.assertNotIn("Traceback", result.stderr)
        return result.returncode, result.stdout + result.stderr


class AnswerTest(RepoCase):
    def one(self, body):
        self.settings(("Bash", self.hook("one.sh", body)))
        return self.check()

    def test_each_answer_has_its_status(self):
        for status, body in (
                (0, "exit 0"),
                (0, f"echo '{answer('allow')}'"),
                (2, f"echo '{answer('deny')}'"),
                (2, "echo 'the reason' >&2; exit 2"),
                (2, """echo '{"decision": "block", "reason": "the reason"}'"""),
                (2, """echo '{"continue": false, "stopReason": "the reason"}'"""),
                (3, f"echo '{answer('ask')}'"),
                (4, "exit 7"), (4, "echo no json"), (4, "echo '[1]'"),
                (4, f"echo '{answer('something-new')}'"),
                (4, """echo '{"systemMessage": "jq is missing, so this was NOT checked"}'""")):
            with self.subTest(body=body):
                found, output = self.one(body)
                self.assertEqual(found, status, output)
                if status in (2, 3):
                    self.assertIn("the reason", output)

    def test_a_reminder_is_printed_and_is_no_objection(self):
        status, output = self.one("""echo '{"hookSpecificOutput": """
                                  """{"additionalContext": "remember this"}}'""")
        self.assertEqual(status, 0)
        self.assertIn("NOTE", output)
        self.assertIn("remember this", output)

    def test_the_worst_answer_wins(self):
        self.settings(("Bash", self.hook("ok.sh", "exit 0"),
                       self.hook("crash.sh", "exit 7"),
                       self.hook("ask.sh", f"echo '{answer('ask')}'"),
                       self.hook("deny.sh", f"echo '{answer('deny')}'")))
        self.assertEqual(self.check()[0], 2)

    def test_what_the_hook_gets(self):
        self.settings(("Bash", self.hook("see.sh", f'printf %s "$input" > {self.tmp}/seen')))
        self.assertEqual(self.check("git status; touch made", "--cwd", str(self.tmp))[0], 0)
        seen = json.loads((self.tmp / "seen").read_text())
        self.assertEqual((seen["hook_event_name"], seen["tool_name"], seen["tool_input"],
                          seen["cwd"]), ("PreToolUse", "Bash",
                                         {"command": "git status; touch made"}, str(self.tmp)))
        self.assertFalse((self.tmp / "made").exists())

    def test_output_cannot_control_the_terminal(self):
        status, output = self.one(r"printf 'a\033[2Jb\007%s' $(seq 3000) >&2; exit 2")
        self.assertEqual(status, 2)
        self.assertNotIn("\x1b", output)
        self.assertNotIn("\x07", output)
        self.assertIn("[truncated]", output)


class SettingsTest(RepoCase):
    def test_matchers(self):
        deny = self.hook("deny.sh", f"echo '{answer('deny')}'")
        for matcher, status in (("Bash", 2), ("Read|Bash", 2), ("", 2), ("*", 2),
                                ("Ba.*", 2), ("(", 2), ("Edit", 4), ("BashOutput", 4)):
            with self.subTest(matcher=matcher):
                self.settings((matcher, deny))
                self.assertEqual(self.check()[0], status)

    def test_nothing_to_check_with_is_not_a_yes(self):
        for text in (None, "{}", "no json", "[]"):
            with self.subTest(text=text):
                path = self.repo / ".claude/settings.json"
                path.parent.mkdir(exist_ok=True)
                if text is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_text(text)
                status, output = self.check()
                self.assertEqual(status, 4)
                self.assertIn("NOT FULLY CHECKED", output)

    def test_a_linked_settings_file_and_the_other_folder(self):
        self.settings(("Bash", self.hook("deny.sh", f"echo '{answer('deny')}'",
                                         ".claude/hooks").replace("$CLAUDE_PROJECT_DIR",
                                                                  "${CLAUDE_PROJECT_DIR}")))
        real = self.repo / ".agents/settings.json"
        real.parent.mkdir(exist_ok=True)
        (self.repo / ".claude/settings.json").rename(real)
        (self.repo / ".claude/settings.json").symlink_to("../.agents/settings.json")
        self.assertEqual(self.check()[0], 2)

    def test_the_repository_of_the_current_folder(self):
        self.settings(("Bash", self.hook("deny.sh", f"echo '{answer('deny')}'")))
        inside = self.repo / "sub"
        inside.mkdir()
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--", "ls"], cwd=inside,
                                capture_output=True, text=True, env=ENV)
        self.assertEqual(result.returncode, 2, result.stderr)


class MatcherTest(RepoCase):
    def test_spaces_in_a_list_of_tools(self):
        entry = self.hook("no.sh", f"echo '{answer('deny')}'")
        for matcher in ("Bash|Edit", "Bash | Edit", "Edit | Bash", " Bash ", "Edit, Bash"):
            with self.subTest(matcher):
                self.settings((matcher, entry))
                self.assertEqual(self.check()[0], 2)


class RefusalTest(RepoCase):
    """The settings come from the repository, so an entry runs only when it is one script
    in a folder for hooks."""

    def test_entries_that_are_refused(self):
        made = self.tmp / "made"
        body = f"touch {made}"
        script = self.hook("ok.sh", body)
        self.hook("plain.sh", body)
        (self.repo / ".agents/hooks/plain.sh").chmod(0o644)
        outside = self.hook("outside.sh", body, "tools")
        (self.repo / ".agents/hooks/link.sh").symlink_to(self.repo / "tools/outside.sh")
        for entry in (f"touch {made}; true", f"{script} extra", f"$(touch {made})",
                      f"`touch {made}`", outside, '"$CLAUDE_PROJECT_DIR/.agents/hooks/link.sh"',
                      '"$CLAUDE_PROJECT_DIR/.agents/hooks/plain.sh"',
                      '"$CLAUDE_PROJECT_DIR/.agents/hooks/absent.sh"', '"', "", None,
                      {"type": "command", "command": script, "args": ["--strict"]},
                      {"type": "prompt", "prompt": "Is this safe?"}):
            with self.subTest(entry=entry):
                self.settings(("Bash", entry))
                status, output = self.check()
                self.assertEqual(status, 4, output)
                self.assertFalse(made.exists(), "the entry ran")


@unittest.skipUnless(shutil.which("jq"), "the guard needs jq")
class GitGuardTest(RepoCase):
    def setUp(self):
        super().setUp()
        (self.repo / ".helen").mkdir()
        (self.repo / ".helen/config.toml").write_text(
            'skills = []\n[hooks]\nscripts = ["git-guard"]\n')
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts/helen.py"), "hooks", "sync",
                        "--from", str(ROOT), "--repo", str(self.repo)], check=True,
                       capture_output=True, env=ENV)
        self.git("add", "-A")
        self.git("commit", "-qm", "one")
        (self.repo / ".helen/config.toml").write_text("changed\n")

    def test_the_guard_that_helen_installs(self):
        status, output = self.check("git reset --hard", "--cwd", str(self.repo))
        self.assertEqual(status, 2, output)
        self.assertEqual(self.check("git status", "--cwd", str(self.repo))[0], 0)


if __name__ == "__main__":
    unittest.main()
