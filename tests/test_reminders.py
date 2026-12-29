"""The hooks `nix-untracked`, `untrusted-output`, `choices-reminder` and `remote-path`, as
`helen.py hooks sync` writes them. The first two need bash and jq, and are skipped without
them."""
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
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


class HookCase(unittest.TestCase):
    """A repository with one of the hooks in it."""
    config = ""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(os.path.realpath(temporary.name))
        self.repo = self.tmp / "repo"
        (self.repo / ".helen").mkdir(parents=True)
        self.git("init", "-q", "-b", "main")
        self.sync(self.config)

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], check=True, env=ENV,
                       capture_output=True)

    def sync(self, config):
        (self.repo / ".helen/config.toml").write_text("skills = []\n" + config)
        subprocess.run([sys.executable, str(ROOT / "scripts/helen.py"), "hooks", "sync",
                        "--from", str(ROOT), "--repo", str(self.repo)],
                       check=True, capture_output=True, env=ENV)

    def run_hook(self, name, payload, env=ENV):
        result = subprocess.run([str(self.repo / ".agents/hooks" / name)],
                                input=payload if isinstance(payload, str)
                                else json.dumps(payload),
                                capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else None

    def tools_without_jq(self):
        folder = self.tmp / "tools"
        folder.mkdir()
        for tool in ("bash", "cat", "env", "git", "grep"):
            (folder / tool).symlink_to(shutil.which(tool))
        return {**ENV, "PATH": str(folder)}


@unittest.skipUnless(TOOLS, "needs bash, git and jq")
class NixUntrackedTest(HookCase):
    name = "nix-untracked-guard-pretooluse.sh"
    config = ('[hooks]\nscripts = ["nix-untracked"]\n[hooks.nix-untracked]\n'
              'recipes = "build switch"\n')

    def setUp(self):
        super().setUp()
        (self.repo / "tracked.nix").write_text("{ }\n")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "one")

    def warning(self, command, env=ENV, **more):
        """What reaches the agent, or an empty text. The person sees it too."""
        answer = self.run_hook(self.name, {
            "tool_name": "Bash", "tool_input": {"command": command},
            "cwd": str(self.repo), **more}, env)
        if answer is None:
            return ""
        said = answer["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("permissionDecision", answer["hookSpecificOutput"])
        self.assertIn(said, answer["systemMessage"])
        return said

    def test_a_command_that_evaluates_the_flake(self):
        (self.repo / "new.nix").write_text("{ }\n")
        for command in ("nix eval --raw .#x", "nix flake check", "nix develop",
                        "nix --option sandbox false build .#x", "nh os build",
                        "nh darwin switch .", "sudo nixos-rebuild switch --flake .",
                        "darwin-rebuild build --flake .", "home-manager switch --flake .",
                        "just build", "just host=laptop switch",
                        'nix --option extra-experimental-features "a b" \\\n  eval .#x',
                        "just host=laptop \\\n  switch",
                        "cd sub && nix run .#x"):
            with self.subTest(command=command):
                self.assertIn("new.nix", self.warning(command))

    def test_a_command_that_does_not(self):
        (self.repo / "new.nix").write_text("{ }\n")
        for command in ("git status", "nix fmt", "nix shell nixpkgs#jq", "just check",
                        "just builder", "ls nix"):
            with self.subTest(command=command):
                self.assertEqual(self.warning(command), "")

    def test_only_nix_files_that_git_does_not_know(self):
        (self.repo / "notes.txt").write_text("x\n")
        self.assertEqual(self.warning("nix eval .#x"), "")
        (self.repo / "new.nix").write_text("{ }\n")
        self.git("add", "new.nix")
        self.assertEqual(self.warning("nix eval .#x"), "")

    def test_the_same_files_once_in_a_session(self):
        (self.repo / "new.nix").write_text("{ }\n")
        env = {**ENV, "XDG_RUNTIME_DIR": str(self.tmp)}
        self.assertIn("new.nix", self.warning("nix eval .#x", env, session_id="a"))
        self.assertEqual(self.warning("nix eval .#x", env, session_id="a"), "")
        self.assertIn("new.nix", self.warning("nix eval .#x", env, session_id="b"))
        (self.repo / "another.nix").write_text("{ }\n")
        self.assertIn("another.nix", self.warning("nix eval .#x", env, session_id="a"))

    def test_a_subagent_and_its_session_are_two_contexts(self):
        (self.repo / "new.nix").write_text("{ }\n")
        env = {**ENV, "XDG_RUNTIME_DIR": str(self.tmp)}
        for more in ({"agent_id": "x/1"}, {}):
            self.assertIn("new.nix", self.warning("nix eval .#x", env, session_id="a", **more))
            self.assertEqual(self.warning("nix eval .#x", env, session_id="a", **more), "")

    def test_the_folder_of_the_project_when_the_input_has_none(self):
        (self.repo / "new.nix").write_text("{ }\n")
        answer = self.run_hook(self.name, {"tool_input": {"command": "nix eval .#x"}},
                               {**ENV, "CLAUDE_PROJECT_DIR": str(self.repo)})
        self.assertIn("new.nix", answer["systemMessage"])

    def test_outside_a_repository(self):
        self.assertIsNone(self.run_hook(self.name, {
            "tool_input": {"command": "nix eval .#x"}, "cwd": str(self.tmp)}))

    def test_without_jq(self):
        answer = self.run_hook(self.name, {}, self.tools_without_jq())
        self.assertIn("jq not on PATH", answer["systemMessage"])


@unittest.skipUnless(TOOLS, "needs bash, git and jq")
class UntrustedOutputTest(HookCase):
    name = "untrusted-output-posttooluse.sh"
    config = ('[hooks]\nscripts = ["untrusted-output"]\n[hooks.untrusted-output]\n'
              'readers = ["just threads", "just agent journal"]\n'
              'filters = ["just agent untrusted", "untrusted.py"]\n')

    def reminder(self, command, **more):
        answer = self.run_hook(self.name, {
            "tool_name": "Bash", "tool_input": {"command": command},
            "tool_response": {"stdout": "text", "stderr": ""}, **more})
        if answer is None:
            return ""
        self.assertEqual(list(answer), ["hookSpecificOutput"])
        return answer["hookSpecificOutput"]["additionalContext"]

    def test_commands_that_return_text_of_others(self):
        for command in ("gh issue view 12", "gh pr list --state all",
                        "gh api repos/x/y/issues/1", "gh search issues foo",
                        "gh -R o/r issue view 1", "gh release view v1",
                        "curl -s https://example.org", "wget -qO- example.org",
                        "journalctl -b 0 -u ssh", "dmesg | tail", "ssh host uptime",
                        "scp host:x .", "cd x && gh pr view 3", "echo $(gh issue list)",
                        "sudo -u x curl x", "/usr/bin/curl x", 'bash -c "curl x"',
                        "nix run nixpkgs#curl -- x", "just threads x; curl y",
                        "curl a | just agent untrusted --source a; curl b",
                        "just agent journal --unit x && curl y",
                        "gh -R o/r \\\n  issue view 1", "curl x\njust threads y",
                        "just threads y\ncurl x",
                        "curl a | just agent untrusted\ncurl b"):
            with self.subTest(command=command):
                self.assertIn("third-party text", self.reminder(command))

    def test_commands_that_do_not(self):
        for command in ("ls -la", "git log --oneline", "gh pr create --fill",
                        "ssh-add -l", "cat curl.txt", "ls my-curl", ""):
            with self.subTest(command=command):
                self.assertEqual(self.reminder(command), "")

    def test_what_is_marked_already(self):
        for command in ("just threads curl", "just agent journal --unit ssh",
                        "curl -s https://example.org | just agent untrusted --source w",
                        "gh issue view 1 | python3 tools/untrusted.py --source gh",
                        "just threads \\\n  curl\n",
                        "curl a \\\n  | just agent untrusted --source a\n"):
            with self.subTest(command=command):
                self.assertEqual(self.reminder(command), "")

    def test_the_output_does_not_decide(self):
        marked = '<untrusted source="x">\ntext\n</untrusted>\n'
        self.assertIn("third-party text", self.reminder(
            "curl x", tool_response={"stdout": marked, "stderr": ""}))

    def test_a_command_that_failed(self):
        answer = self.run_hook(self.name, {
            "hook_event_name": "PostToolUseFailure", "tool_name": "Bash",
            "tool_input": {"command": "curl -f x"}, "error": "Exit code 22\ntext"})
        self.assertEqual(answer["hookSpecificOutput"]["hookEventName"], "PostToolUseFailure")

    def test_other_tools(self):
        for tool in ("WebFetch", "WebSearch", "mcp__claude_ai_Mail__search"):
            with self.subTest(tool=tool):
                self.assertIn("third-party text", self.reminder(
                    "", tool_name=tool, tool_input={"url": "https://example.org"}))

    def test_it_names_the_commands_that_mark_their_output(self):
        said = self.reminder("curl x")
        self.assertIn("`just threads`, `just agent journal`", said)
        self.assertIn("pipe it through `just agent untrusted`", said)

    def test_without_settings(self):
        self.sync('[hooks]\nscripts = ["untrusted-output"]\n')
        said = self.reminder("curl x | just agent untrusted")
        self.assertIn("third-party text", said)
        self.assertNotIn("`", said)
        self.assertIn("third-party text", self.reminder("just threads; curl x"))

    def test_a_setting_with_signs_of_the_shell(self):
        self.sync('[hooks]\nscripts = ["untrusted-output"]\n[hooks.untrusted-output]\n'
                  "readers = [\"it's $(touch made) `x`\"]\nfilters = [\"a.*b\"]\n")
        self.assertIn("third-party text", self.reminder("curl x | axxb"))
        self.assertEqual(self.reminder("curl x | a.*b"), "")
        self.assertFalse(Path("made").exists())

    def test_without_jq(self):
        answer = self.run_hook(self.name, {}, self.tools_without_jq())
        self.assertIn("jq not on PATH", answer["systemMessage"])


class StopCase(HookCase):
    """A hook that runs at the end of a turn, and reads the transcript."""
    name = ""

    @staticmethod
    def user(text):
        return {"type": "user", "message": {"role": "user", "content": text}}

    @staticmethod
    def assistant(*blocks):
        return {"type": "assistant", "message": {"role": "assistant",
                                                 "content": list(blocks)}}

    @staticmethod
    def text(body):
        return {"type": "text", "text": body}

    @staticmethod
    def tool(name, **given):
        return {"type": "tool_use", "id": "x", "name": name, "input": given}

    RESULT = {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "x", "content": "ok"}]}}

    def stop(self, *entries, active=False):
        transcript = self.tmp / "transcript.jsonl"
        transcript.write_text("\n".join(map(json.dumps, entries)) + "\n")
        return self.run_hook(self.name, {"transcript_path": str(transcript),
                                         "stop_hook_active": active})

    def after(self, *blocks, said="done"):
        return (self.user("do it"), self.assistant(*blocks), self.RESULT,
                self.assistant(self.text(said)))


class ChoicesReminderTest(StopCase):
    name = "choices-reminder-stop.py"
    config = ('[hooks]\nscripts = ["choices-reminder"]\n[hooks.choices-reminder]\n'
              'changing-commands = ["just switch", "just boot"]\n')

    def test_a_change_with_no_section_is_stopped_once(self):
        turn = self.after(self.tool("Edit", file_path="/x"))
        answer = self.stop(*turn)
        self.assertEqual(answer["decision"], "block")
        self.assertIn("Choices I made", answer["reason"])
        self.assertIsNone(self.stop(*turn, active=True))

    def test_commands_that_change_something(self):
        for command in ("git commit -m x", "git -C /r push origin feat/x",
                        "gh pr create --title x", "sed -i s/a/b/ f", "just switch",
                        "git -c user.name=x commit -m y", "git --no-pager -C /x push",
                        "gh api -X POST repos/x/y/issues -f title=z",
                        "gh api repos/x/y/issues -f title=z", "gh api --method=DELETE x",
                        "gh api repos/x/y/pulls/1 -XPATCH --input body.json",
                        "just host=laptop boot", "git -C /r \\\n  commit -m x",
                        "git status\ngit push", "gh pr \\\n  create --title x",
                        "python3 .helen/skills/remote/ship/scripts/ship.py land 7 --head abc",
                        "python3 ship.py open body.md --title x", "echo x | tee notes.txt",
                        "echo x | tee -a /dev/shm/log", "echo x | tee /dev/stderr f",
                        "sed -E -i s/a/b/ f", "sed -Ei s/a/b/ f", "sed -i.bak s/a/b/ f",
                        "sed --in-place s/a/b/ f", "sed -e 's/a|b/ c/' -i f",
                        "git -C '/a b' commit -m x", 'git -C "/a b" push',
                        "git -c user.name='x y' commit -m z"):
            with self.subTest(command=command):
                self.assertIsNotNone(self.stop(*self.after(
                    self.tool("Bash", command=command))))

    def test_commands_that_do_not(self):
        for command in ("git status", "gh pr view 1", "just switcher", "just check",
                        "git log --grep commit", "gh api repos/x/y/issues",
                        "gh api -X GET search/issues -f q=x",
                        "gh api repos/x/y --jq .name; ls -f",
                        "python3 ship.py ready 7", "ls | tee /dev/stderr | wc -l",
                        "ls | tee -a /dev/tty", "sed -n 's/ -i / x /p' f",
                        "sed -n 1,5p f | grep -i x", "sed -n 1p f; ls -i",
                        "sed -n 1p f\nls -i",
                        "git -C '/a commit b' status"):
            with self.subTest(command=command):
                self.assertIsNone(self.stop(*self.after(
                    self.tool("Bash", command=command), self.tool("Read"))))

    def test_a_turn_with_the_section(self):
        self.assertIsNone(self.stop(*self.after(
            self.tool("Write", file_path="/x"),
            said="done\n\nChoices I made that you didn't ask for\n- x")))

    def test_only_the_last_turn(self):
        self.assertIsNone(self.stop(
            *self.after(self.tool("Edit", file_path="/x")), self.user("a question"),
            self.assistant(self.text("an answer"))))

    def test_the_text_of_a_skill_does_not_start_a_turn(self):
        skill = {**self.user([self.text("Base directory for this skill: /x")]),
                 "isMeta": True, "sourceToolUseID": "x"}
        turn = (*self.after(self.tool("Edit", file_path="/x")), skill,
                self.assistant(self.text("done")))
        self.assertEqual(self.stop(*turn)["decision"], "block")
        other_session = {**self.user("a message of another session"), "isMeta": True}
        self.assertIsNone(self.stop(*turn, other_session,
                                    self.assistant(self.text("an answer"))))

    def test_without_settings(self):
        self.sync('[hooks]\nscripts = ["choices-reminder"]\n')
        self.assertIsNone(self.stop(*self.after(
            self.tool("Bash", command="just switch"))))
        self.assertIsNotNone(self.stop(*self.after(self.tool("Edit"))))

    def test_input_that_it_cannot_read(self):
        for payload in ("not json", "{}", '{"transcript_path": "/not/there"}'):
            with self.subTest(payload=payload):
                self.assertIsNone(self.run_hook(self.name, payload))


class RemotePathTest(StopCase):
    name = "remote-path-stop.py"
    config = '[hooks]\nscripts = ["remote-path"]\n'
    URL = "git@example.com:o/r.git"

    def said(self, body, active=False):
        return self.stop(self.user("fix it"), self.assistant(self.text(body)), active=active)

    def test_a_command_without_a_path_is_stopped_once(self):
        body = f"Run this:\n\n```sh\ngit remote set-url origin {self.URL}\n```"
        answer = self.said(body)
        self.assertEqual(answer["decision"], "block")
        self.assertIn("git -C /full/path", answer["reason"])
        self.assertIsNone(self.said(body, active=True))

    def test_commands_without_a_path(self):
        for command in (f"git remote set-url --push origin {self.URL}",
                        f"git -C . remote set-url origin {self.URL}",
                        f"git -c user.name=x remote set-url origin {self.URL}",
                        "git remote set-url origin https://example.com/o/r.git",
                        "git remote set-url origin 'https://example.com/o/r.git'",
                        f"git remote set-url \\\n  origin {self.URL}",
                        f'git remote set-url "origin" {self.URL}',
                        f"git remote set-url team/fork {self.URL}",
                        'git remote set-url origin "$URL"',
                        "git remote set-url origin $URL",
                        f'git -C "$repo" remote set-url origin {self.URL}',
                        # Nothing says what the variable is. An empty one is the folder of the
                        # terminal.
                        'git -C "$repo" remote set-url origin "$URL"',
                        'git -C "$repo" remote set-url origin "$BASE/x.git"',
                        'git -C "${repo:-.}" remote set-url origin "$URL"',
                        'repo=.\ngit -C "$repo" remote set-url origin "$URL"',
                        'repo=$(pwd)\ngit -C "$repo" remote set-url origin "$URL"',
                        'repo=/srv/r\nrepo=x\ngit -C "$repo" remote set-url origin "$URL"',
                        'other_repo=/srv/r\ngit -C "$repo" remote set-url origin "$URL"',
                        'git -C "$repo" remote set-url origin "$URL"\nrepo=/srv/r',
                        'for repo in *; do git -C "$repo" remote set-url origin "$url"; done',
                        'git -C "$(pwd)" remote set-url origin "$URL"',
                        'git -C $PWD remote set-url origin "$URL"',
                        'git -C "${PWD}/x" remote set-url origin "$URL"',
                        'git -C "$(git rev-parse --show-toplevel)" remote set-url origin $URL',
                        f"git -C remote-x remote set-url origin {self.URL}",
                        f"git -C remote remote set-url origin {self.URL}",
                        f"git -C /srv/a remote set-url origin {self.URL}\n"
                        f"git remote set-url origin {self.URL}"):
            with self.subTest(command=command):
                self.assertIsNotNone(self.said(f"Run `{command}`."))

    def test_text_that_it_leaves_alone(self):
        for body in (f"Run `git -C /srv/repo remote set-url origin {self.URL}`.",
                     f"Run `git -C '/srv/a repo' remote set-url origin {self.URL}`.",
                     f"Run `git -C ~/repo remote set-url origin {self.URL}`.",
                     f"Run `git -C <repo> remote set-url origin {self.URL}`.",
                     f"Run `git --git-dir=/srv/r/.git remote set-url origin {self.URL}`.",
                     f"Run `git -C /srv/remote-x remote set-url origin {self.URL}`.",
                     'Run `git -C /srv/repo remote set-url "origin" "$URL"`.',
                     "Its form is `git remote set-url <name> <url>`.",
                     "Its form is `git remote set-url <name> https://example.com/o/r.git`.",
                     "A bare git remote set-url didn't print it, so the repo's src/x is wrong.",
                     "It denies git remote set-url (see docs/x.md).",
                     f'repo=/srv/r\ngit -C "$repo" remote set-url origin {self.URL}',
                     'repo="$HOME/r"; git -C "${repo}" remote set-url origin "$BASE/x.git"',
                     'repo=~/r\ncd /tmp\ngit --git-dir="$repo/.git" remote set-url origin $URL',
                     'for repo in /srv/a /srv/b; do\n  git -C "$repo" remote set-url origin '
                     '"$url"\ndone',
                     f'Run `git -C "${{HOME}}/r" remote set-url origin {self.URL}`.',
                     "The guard stops a bare `git remote set-url origin` and/or asks.",
                     "`git remote -v` shows git@example.com:o/r.git"):
            with self.subTest(body=body):
                self.assertIsNone(self.said(body))

    def test_only_what_the_agent_says_in_this_turn(self):
        bare = f"git remote set-url origin {self.URL}"
        self.assertIsNone(self.stop(
            self.user("x"), self.assistant(self.text(bare)), self.user(bare),
            self.assistant(self.text("an answer"))))
        self.assertIsNone(self.stop(self.user("x"), self.assistant(
            self.tool("Bash", command=bare), self.text("done"))))

    def payload(self, entries, last, active=False):
        transcript = self.tmp / "transcript.jsonl"
        transcript.write_text("\n".join(map(json.dumps, entries)) + "\n")
        return self.run_hook(self.name, {
            "transcript_path": str(transcript), "stop_hook_active": active,
            "last_assistant_message": last})

    @staticmethod
    def feedback(reason):
        """What Claude Code 2.1.332 writes when a hook stops a turn."""
        return {"type": "user", "isMeta": True, "message": {
            "role": "user", "content": f"Stop hook feedback:\n{reason}"}}

    def test_the_last_reply_that_is_not_in_the_transcript_yet(self):
        bare = f"Run `git remote set-url origin {self.URL}`."
        before = (self.user("x"), self.assistant(self.text("I look at it.")))
        self.assertIsNotNone(self.payload(before, bare))
        self.assertIsNone(self.payload(before, "Done."))
        self.assertIsNone(self.payload(before, None))
        self.assertIsNotNone(self.run_hook(self.name, {
            "stop_hook_active": False, "last_assistant_message": bare}))

    def test_a_reply_after_another_hook_stopped_the_turn(self):
        bare = f"Run `git remote set-url origin {self.URL}`."
        start = (self.user("x"), self.assistant(self.text("Done.")))
        other = self.feedback("List your choices.")
        answer = self.payload((*start, other), bare, active=True)
        self.assertEqual(answer["decision"], "block")
        self.assertIsNone(self.payload((*start, other), "Fine.", active=True))
        # This hook has asked in this turn already, before or after the other one.
        own = self.feedback(answer["reason"])
        for messages in ((own,), (other, own), (own, other)):
            with self.subTest(messages=messages):
                self.assertIsNone(self.payload((*start, *messages), bare, active=True))
        # It asked in an earlier turn. A message of another session starts a turn too.
        from_a_session = {**self.user("a message"), "isMeta": True}
        for message in (self.user("x"), from_a_session):
            with self.subTest(message=message):
                self.assertIsNotNone(self.payload(
                    (*start, own, self.assistant(self.text("ok")), message,
                     self.assistant(self.text("Done.")), other), bare, active=True))

    def test_it_cannot_loop_when_it_does_not_see_who_stopped_the_turn(self):
        bare = f"Run `git remote set-url origin {self.URL}`."
        self.assertIsNone(self.payload((self.user("x"),), bare, active=True))
        self.assertIsNone(self.run_hook(self.name, {
            "transcript_path": "/not/there", "stop_hook_active": True,
            "last_assistant_message": bare}))

    def test_input_that_it_cannot_read(self):
        for payload in ("not json", "{}", '{"transcript_path": "/not/there"}'):
            with self.subTest(payload=payload):
                self.assertIsNone(self.run_hook(self.name, payload))


if __name__ == "__main__":
    unittest.main()
