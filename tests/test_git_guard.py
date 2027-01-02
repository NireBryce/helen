"""The hook `git-guard`, as `helen.py hooks sync` writes it, against throwaway git
repositories. It needs bash and git, and skips without them."""
import ast
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS = all(map(shutil.which, ("bash", "git")))
# A person's git config can sign commits, and would then wait for an approval.
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
# The module writes the hook here, so that the tests read what a repository gets.
REPO = pathlib.Path(tempfile.mkdtemp(prefix="git-guard-tests-"))
HOOKS = REPO / ".agents/hooks"
CONFIG = """\
skills = []
[hooks]
scripts = ["git-guard"]
[hooks.git-guard]
trunks = "main experimental"
message-commands = ["just agent commit"]
"""


def setUpModule():
    if not TOOLS:
        raise unittest.SkipTest("needs bash and git")
    git(REPO, "init", "-q")
    (REPO / ".helen").mkdir()
    (REPO / ".helen/config.toml").write_text(CONFIG)
    subprocess.run([sys.executable, str(ROOT / "scripts/helen.py"), "hooks", "sync",
                    "--from", str(ROOT), "--repo", str(REPO)], check=True,
                   capture_output=True)


def tearDownModule():
    shutil.rmtree(REPO, ignore_errors=True)


def hook_env():
    """The environment, without what makes the hook answer for another harness."""
    return {name: value for name, value in os.environ.items()
            if name not in ("ZCODE_PROJECT_DIR", "GUARD_ASK_ENFORCED")}


def run_guard(script, payload):
    """What the hook answers to this input, or None."""
    proc = subprocess.run(
        ["bash", str(script)], input=json.dumps(payload).encode(),
        capture_output=True, timeout=60, env=hook_env())
    if proc.returncode != 0:
        raise AssertionError(
            f"{script.name} exited {proc.returncode} -- a guard that errors "
            f"is a guard that does not run. stderr:\n"
            f"{proc.stderr.decode(errors='replace')}")
    out = proc.stdout.decode()
    return json.loads(out) if out.strip() else None


def run_hook_raw(script, payload, env=None, cwd=None):
    """Run a hook; return (returncode, stdout text)."""
    returncode, stdout, _ = run_hook_with_stderr(script, payload, env, cwd)
    return returncode, stdout


def run_hook_with_stderr(script, payload, env=None, cwd=None):
    """Run a hook; return (returncode, stdout text, stderr text)."""
    proc = subprocess.run(
        ["bash", str(script)], input=json.dumps(payload).encode(),
        capture_output=True, timeout=60, env=env, cwd=cwd)
    return proc.returncode, proc.stdout.decode(), proc.stderr.decode()


def make_repo(prefix="guard-repo-"):
    """A throwaway git repo with one commit; caller removes it."""
    repo = pathlib.Path(tempfile.mkdtemp(prefix=prefix))
    git(repo, "-c", "init.defaultBranch=main", "init", "-q")
    # git tidies up in the background after a commit, and a copy of the folder fails then.
    git(repo, "config", "maintenance.auto", "false")
    (repo / "tracked.txt").write_text("a\n")
    git(repo, "add", "tracked.txt")
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit",
        "-q", "-m", "init")
    return repo


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout


def bash_payload(command, cwd=None):
    return {"tool_name": "Bash", "tool_input": {"command": command},
            "cwd": str(cwd or REPO)}


def model_context(out):
    """What reaches the model: hookSpecificOutput.additionalContext.
    systemMessage is shown only to the human, so a warning or ask that
    lives only there never reaches the agent."""
    hso = (out or {}).get("hookSpecificOutput", {})
    return hso.get("additionalContext", "") if hso.get(
        "hookEventName") == "PreToolUse" else ""


class GuardCase(unittest.TestCase):
    def assertAsk(self, script, command, needle=None, cwd=None):
        out = run_guard(script, bash_payload(command, cwd))
        decision = (out or {}).get("hookSpecificOutput", {}).get(
            "permissionDecision")
        self.assertEqual(
            decision, "ask",
            f"{script.name} did not ask for confirmation on: {command!r}\n"
            f"stdout was: {out}")
        if needle:
            text = " ".join(filter(None, [
                (out or {}).get("systemMessage", ""),
                (out or {}).get("hookSpecificOutput", {}).get(
                    "permissionDecisionReason", "")]))
            self.assertIn(needle, text)
        return out

    def assertDeny(self, script, command, needle=None, cwd=None):
        out = run_guard(script, bash_payload(command, cwd))
        hso = (out or {}).get("hookSpecificOutput", {})
        self.assertEqual(
            hso.get("permissionDecision"), "deny",
            f"{script.name} did not deny: {command!r}\nstdout was: {out}")
        # A deny travels with a systemMessage so the human sees it too.
        self.assertTrue((out or {}).get("systemMessage"))
        if needle:
            self.assertIn(needle, hso.get("permissionDecisionReason", ""))
        return out

    def assertPass(self, script, command, cwd=None):
        out = run_guard(script, bash_payload(command, cwd))
        decision = (out or {}).get("hookSpecificOutput", {}).get(
            "permissionDecision")
        self.assertIsNone(
            decision,
            f"{script.name} flagged a command that should pass: "
            f"{command!r}\nstdout was: {out}")

    def assertZcodeDeny(self, script, command, needle=None, cwd=None):
        """The same guard as ZCode runs it, where an ask is a deny. The reason has
        to be in additionalContext, which is what reaches the agent there."""
        rc, raw = run_hook_raw(script, zcode_payload(bash_payload(command, cwd)),
                               zcode_env())
        self.assertEqual(rc, 0)
        out = json.loads(raw) if raw.strip() else None
        hso = (out or {}).get("hookSpecificOutput", {})
        self.assertEqual(
            hso.get("permissionDecision"), "deny",
            f"{script.name} did not deny under ZCode: {command!r}\n"
            f"stdout was: {out}")
        self.assertTrue((out or {}).get("systemMessage"))
        if needle:
            self.assertIn(needle, hso.get("permissionDecisionReason", ""))
        self.assertTrue(model_context(out),
                        f"{script.name} deny carries no additionalContext")
        return out


def zcode_payload(payload):
    """A hook payload as ZCode builds it, with camelCase event fields beside the
    snake_case ones."""
    return {**payload, "hookEventName": payload.get("hook_event_name",
                                                    "PreToolUse"),
            "transcriptPath": "/tmp/zcode-transcript.jsonl"}


def zcode_env():
    """The environment as ZCode presents it to a hook: ZCODE_PROJECT_DIR set."""
    env = hook_env()
    env["ZCODE_PROJECT_DIR"] = str(REPO)
    return env


class GitGuardPreToolUse(GuardCase):
    script = HOOKS / "git-guard-pretooluse.sh"

    def test_ask_reaches_the_model(self):
        out = self.assertAsk(self.script, "git push --force origin x")
        self.assertIn("force push", model_context(out))

    def test_force_push_trips(self):
        self.assertAsk(self.script, "git push -f origin main")

    def test_force_long_form_trips(self):
        self.assertAsk(self.script, "git push --force origin experimental")

    def test_a_plus_before_the_refspec_is_a_force_push(self):
        for cmd in ("git push origin +main", "git push origin +HEAD:main",
                    "git push origin '+main'", "git push -u origin +feat/x:feat/x"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "force push")

    def test_a_lease_does_not_hide_a_force_push(self):
        for cmd in ("git push --force-with-lease origin a && git push -f origin b",
                    "git push -f origin b; git push --force-with-lease origin a",
                    "git push --force --force-with-lease origin main"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "force push")

    def test_push_prune_trips(self):
        self.assertAsk(self.script, "git push --prune origin", "deletes")
        self.assertPass(self.script, "git fetch --prune origin && git push origin x")

    def test_force_with_lease_passes(self):
        self.assertPass(self.script, "git push --force-with-lease origin main")

    def test_push_delete_trips(self):
        self.assertAsk(self.script, "git push origin --delete some-branch")

    def test_push_colon_refspec_trips(self):
        for cmd in ("git push origin :some-branch", 'git push origin ":some-branch"',
                    "git push origin ':refs/heads/some-branch'"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "deletes a remote branch")

    def test_quotes_around_a_plain_word_change_nothing(self):
        for cmd in ('git push "--force" origin x', "git push '-f' origin x",
                    'git branch "-D" x', "git stash 'drop'"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd)
        repo = self.repo()
        for cmd in ('git "reset" --hard', "git reset '--hard'", 'git checkout "."',
                    f'git -C "{repo}" reset --hard'):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)
        (repo / "tracked.txt").write_text("changed\n")
        for cmd in ('git "reset" --hard', "git reset '--hard'", 'git checkout "."',
                    'git checkout -- "tracked.txt"'):
            with self.subTest(cmd):
                self.assertDeny(self.script, cmd, "tracked.txt", cwd=repo)

    def test_deleting_what_only_the_reflog_has_asks(self):
        for cmd in ("git reflog expire --expire=now --all", "git reflog delete HEAD@{1}",
                    "git gc --prune=now", "git gc --prune=all --quiet",
                    "git update-ref -d refs/heads/x"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd)
        for cmd in ("git reflog", "git reflog show main", "git gc", "git gc --auto",
                    "git update-ref refs/heads/x HEAD"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd)

    def test_a_new_url_of_a_remote_needs_the_path_of_the_repository(self):
        url = "git@example.com:o/r.git"
        for cmd in (f"git remote set-url origin {url}",
                    f"git remote set-url --push origin {url}",
                    f"git -C . remote set-url origin {url}",
                    f"git -C ../other remote set-url origin {url}",
                    f'git -C "$repo" remote set-url origin {url}',
                    f"cd /srv/repo && git remote set-url origin {url}",
                    f"git -c user.name=x remote set-url origin {url}",
                    f"git status\ngit remote set-url origin {url}"):
            with self.subTest(cmd):
                self.assertDeny(self.script, cmd, "git -C /full/path")
        self.assertAsk(self.script, f"bash -c 'git remote set-url origin {url}'",
                       "git -C /full/path")
        for cmd in (f"git -C /srv/repo remote set-url origin {url}",
                    f"git -C '/srv/a repo' remote set-url origin {url}",
                    f"git -C ~/repo remote set-url origin {url}",
                    f"git -c user.name=x -C /srv/repo remote set-url origin {url}",
                    f"git --git-dir=/srv/repo/.git remote set-url origin {url}",
                    f"git --git-dir /srv/repo/.git remote set-url origin {url}",
                    f"bash -c 'git -C /srv/repo remote set-url origin {url}'",
                    "git remote -v", "git remote get-url origin",
                    "grep -rn 'git remote set-url origin' docs"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd)

    def test_a_url_in_a_text_does_not_hide_that_work_would_be_lost(self):
        repo = self.repo()
        (repo / "tracked.txt").write_text("changed\n")
        self.assertDeny(self.script, "git reset --hard; bash -c 'git remote set-url origin x:y'",
                        "tracked.txt", cwd=repo)

    def test_a_url_in_a_text_does_not_hide_another_reason_to_ask(self):
        """The person who answers sees only what the guard says."""
        url = "sudo git remote set-url origin x:y"
        for second, reason in (("git push --force", "force push"),
                               ('git -C "$place" reset --hard', "couldn't tell which repo")):
            for cmd in (f"{url}\n{second}", f"{second}\n{url}"):
                with self.subTest(cmd):
                    self.assertAsk(self.script, cmd, reason)
                    self.assertAsk(self.script, cmd, "git -C /full/path")

    def test_an_ask_has_each_reason(self):
        """The person who answers sees only what the guard says."""
        for cmd, reasons in (
                ("git push --force; git stash drop", ("force push", "stashed changes")),
                ("sudo git checkout -- f; git push --force",
                 ("uncommitted work if the tree is dirty", "force push")),
                ("sudo git -C 'my repo' push --force; git filter-repo --force",
                 ("force push", "history wholesale"))):
            for reason in reasons:
                with self.subTest(cmd=cmd, reason=reason):
                    self.assertAsk(self.script, cmd, reason)

    def test_two_steps_are_not_routine(self):
        """A harness that does not wait for an ask gets a deny for all but one routine step."""
        def decision(cmd):
            out = run_guard(self.script, {**bash_payload(cmd), "hookEventName": "PreToolUse"})
            return (out or {}).get("hookSpecificOutput", {}).get("permissionDecision")
        self.assertEqual(decision("git push origin --delete x"), "ask")
        for cmd in ("git push origin --delete x; git push --force",
                    "bash -c \"git -C 'my repo' push origin --delete x\"",
                    "git push origin --delete x --force"):
            with self.subTest(cmd):
                self.assertEqual(decision(cmd), "deny")

    def test_a_git_command_in_a_text_is_read_as_the_shell_reads_it(self):
        for cmd in ("sudo git remote \\\n  set-url origin x:y",
                    "bash -c 'git remote \\\n  set-url origin x:y'",
                    "GIT_DIR=../other/.git git remote set-url origin x:y",
                    "bash -c 'git --git-dir . remote set-url origin x:y'",
                    "bash -c 'git --work-tree sub remote set-url origin x:y'",
                    "bash -c 'git --config-env Http.x=Y remote set-url origin x:y'",
                    # Git runs these words.
                    "git submodule foreach 'git remote set-url origin x:y'",
                    "git rebase --exec 'git remote set-url origin x:y' main",
                    "git -c alias.x='!git remote set-url origin x:y' x",
                    # The second command is not an argument of the first one.
                    "sudo git submodule foreach \\\n  git remote set-url origin x:y",
                    "bash -c '# the git url \\\ngit remote set-url origin x:y'"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "git -C /full/path")
        for cmd in ("GIT_DIR=../other/.git git remote -v",
                    "bash -c 'git --git-dir /srv/repo/.git remote set-url origin x:y'",
                    "sudo git -C /srv/repo remote \\\n  set-url origin x:y"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd)

    def test_a_certain_git_command_is_not_read_again_as_a_text(self):
        for cmd in ('git commit -m "docs: the guard (git remote set-url origin x:y) $name"',
                    'git commit -m "docs: guard; git remote set-url needs a path" -- *.md',
                    'git log --grep "(git remote set-url)" -- *.md',
                    'git --git-dir="/srv/repo/.git" remote set-url origin "$url"'):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd)

    def test_the_shells_own_rm_after_a_joined_line_is_no_git_command(self):
        repo = self.repo()
        (repo / "tracked.txt").write_text("changed\n")
        for cmd in ("make a \\\n  && rm -rf build", "make a \\\n  || rm -f x",
                    "make a \\\n  ; rm -f x"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)
        for cmd in ("make a \\\n  && git reset --hard", "sudo git \\\n  reset --hard",
                    "make a \\\n  && sudo git rm -f tracked.txt",
                    "echo a \\\\\ngit reset --hard",
                    # In double quotes, the inner shell gets one backslash.
                    'bash -c "git \\\\\nrm -f tracked.txt"'):
            with self.subTest(cmd):
                self.assertTrue(run_guard(self.script, bash_payload(cmd, repo)))

    def spaced(self, changed=True):
        """A folder with a repository `my repo`, which has a file `my file`."""
        top = pathlib.Path(tempfile.mkdtemp(prefix="guard-spaced-"))
        self.addCleanup(shutil.rmtree, top, ignore_errors=True)
        made = self.repo()
        (made / "my file").write_text("a\n")
        git(made, "add", ".")
        git(made, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm",
            "my file")
        shutil.copytree(made, top / "my repo")
        if changed:
            for name in ("tracked.txt", "my file"):
                (top / "my repo" / name).write_text("changed\n")
        return top

    def test_a_folder_with_a_space_in_the_text_of_another_program(self):
        top = self.spaced()
        lost = "git -C 'my repo' checkout -- tracked.txt"
        for cmd in (f"sudo {lost}", f'bash -c "{lost}"', f"bash <<'EOF'\n{lost}\nEOF",
                    f"echo $({lost})", f'git submodule foreach "{lost}"',
                    f'git -c alias.x="!{lost}" x', f'sudo git -c alias.x="!{lost}" x',
                    f'sudo git -c alias.x="!{lost}" status', "sudo git -C my\\ repo restore tracked.txt",
                    'bash -c "git -C \'my repo\' clean -fd; ' + lost + '"',
                    'sudo bash -c "bash -c \\"' + lost + '\\""',
                    "bash -c \"cd /tmp; git -C '" + f"{top}/my repo' reset --hard\"",
                    f"bash -c 'cd /'; sudo {lost}"):
            with self.subTest(cmd):
                self.assertDeny(self.script, cmd, "tracked.txt", cwd=top)
        self.assertDeny(self.script, "sudo git checkout -- 'my file'", "my file",
                        cwd=top / "my repo")
        self.assertAsk(self.script, "bash -c \"cd 'my repo' && git checkout -- tracked.txt\"",
                       cwd=top)

    def test_where_a_text_can_hold_a_folder_with_a_space(self):
        top = self.spaced()
        lost = "git -C 'my repo' checkout -- tracked.txt"
        for cmd in (
                # What the shell runs for a command that only prints, or for `cd`.
                f'bash -c "echo \\$({lost})"', f"echo $(echo $({lost}))",
                f'bash -c "cd \\$({lost})"', f"bash <<'EOF'\ncat \"$({lost})\"\nEOF",
                # After the name of an option, a setting or a variable.
                f'git rebase --exec="{lost}" main', f'git rebase -x"{lost}" main',
                f'git -c core.pager="{lost}" log', f'git -c core.sshCommand="{lost}" fetch',
                f'X="{lost}" make', f'su -c"{lost}"', f'su --command="{lost}"',
                f'GIT_EDITOR="{lost}" git commit', f'bash -c "X=echo {lost}"',
                # A program that `push` and `fetch` start.
                f'git fetch --upload-pack "{lost}" origin', f'git push --exec="{lost}" origin',
                f'sudo git push --receive-pack="{lost}" origin', f'git grep -O"{lost}" x',
                f'git push --ex="{lost}" origin', f'git grep -nO"{lost}" x',
                # The second command of `find`.
                f"find . -exec git add 'a b' \\; -exec {lost} \\;",
                f"find . -exec git add {{}} + -exec {lost} \\;",
                # After a line that the guard cannot read.
                f"bash <<'EOF'\n(( mask = 1 << 2 ))\n{lost}\nEOF",
                f"(( mask = 1 << 2 ))\n{lost}", f'bash -c "{lost}\necho it\'s"',
                f"node <<'EOF'\n// don't\nexecSync(\"{lost}\")\nEOF",
                # What is printed for a shell, and a text with escapes.
                f'bash -c "echo \\"{lost}\\"" | sh', f'sh -c "$(echo "{lost}")"',
                "bash -c $'git -C \\'my repo\\' checkout -- tracked.txt'",
                "bash -c $'cd /tmp\\ngit -C \\x27" + f"{top}/my repo" + "\\x27 checkout .'",
                f'bash -c $"{lost}"',
                # `$(...)` that quotes keep for another program.
                f'bash -c "\\$({lost})"', "bash -c '$(git -C \"my repo\" checkout -- tracked.txt)'",
                "X='$(git -C \"my repo\" checkout -- tracked.txt)' make",
                f"git commit -m \"$(cat <<EOF\nOn $({lost})\nEOF\n)\"",
                "sudo " + "git " * 60 + f'sh -c "{lost}"',
                f"""CMD="cd /tmp; git -C '{top}/my repo' checkout -- tracked.txt"; eval "$CMD\"""",
                f'export GIT_EDITOR="true; {lost}"; git commit',
                f'{{ echo "$(echo "{lost}")"; }} | sh', f'(echo "$(echo "{lost}")") | sh',
                f'flock f sh -c "$(echo "{lost}")"', f'"$SHELL" -c "$(echo "{lost}")"',
                f'sudo -nu me sh -c "$(echo "{lost}")"',
                f'source <(echo "{lost}")', f'. <(echo "{lost}")', f'ssh h "$(echo "{lost}")"',
                f'sudo -u me A=1 sh -c "$(echo "{lost}")"', f'timeout 5 bash -c "$(echo "{lost}")"',
                f'find . -exec sh -c "$(echo "{lost}")" \\;',
                "sudo git -C 'my repo' checkout + -- tracked.txt"):
            with self.subTest(cmd):
                self.assertDeny(self.script, cmd, "tracked.txt", cwd=top)

    def test_a_text_that_goes_to_a_folder_first(self):
        top = self.spaced()
        lost = "cd 'my repo' && git checkout -- 'my file'"
        for cmd in (f'git -c alias.x="!{lost}" x', f'git rebase --exec="{lost}" main',
                    f'git rebase -x"{lost}" main', f'bash -c "{lost}"',
                    "cd 'my repo' && bash -c \"X=cd /tmp; git checkout -- 'my file'\"",
                    "bash -c $'git -C \"my repo\" checkout -- \"my file\"\\0 x'"):
            with self.subTest(cmd):
                self.assertDeny(self.script, cmd, "my file", cwd=top)

    def test_a_name_in_bytes(self):
        top = self.spaced()
        (top / "my repo/caf\u00e9 x").write_text("a\n")
        git(top / "my repo", "add", ".")
        git(top / "my repo", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit",
            "-qm", "more")
        (top / "my repo/caf\u00e9 x").write_text("b\n")
        self.assertDeny(self.script, "bash -c $'git -C \"my repo\" checkout -- "
                        "\"caf\\xc3\\xa9 x\"'", "caf\u00e9 x", cwd=top)

    def test_a_command_after_an_escape(self):
        for cmd in ("bash -c $'echo hi\\ngit restore tracked.txt'",
                    "bash -c $'git checkout --\\ttracked.txt'",
                    "echo $(bash -c $'echo hi\\ngit restore tracked.txt')",
                    "bash -c $'cd /tmp\\nmake'; git checkout -- tracked.txt"):
            with self.subTest(cmd):
                self.assertDeny(self.script, cmd, "tracked.txt", cwd=self.spaced() / "my repo")

    def test_a_line_that_cannot_be_read(self):
        line = "s = 'it\\'s'; os.system('git -C \"my repo\" checkout -- tracked.txt')"
        for text in (line, f"{line}\nprint(1)"):
            with self.subTest(text):
                self.assertAsk(self.script, f"python3 - <<'EOF'\n{text}\nEOF",
                               "could not read all")

    def test_a_text_that_only_mentions_a_folder_with_a_space(self):
        top = self.spaced()
        lost = "git -C 'my repo' checkout -- tracked.txt"
        for cmd in (f'git push -o "{lost}" origin', f'git log --grep="{lost}"',
                    f'bash -c "echo \\"{lost}\\"" | tee log', f'gh pr create --title="{lost}"',
                    f'find . -exec git commit -m "{lost}" \\;',
                    f'time git commit -m "$(echo "{lost}")"', f'X="$(echo "{lost}")"',
                    f'MSG="$(echo "{lost}")"; make; git commit -m "$MSG"',
                    f'git commit -m "$(echo "{lost}")" | sed s/a/b/',
                    f'echo "$(echo "{lost}")" | tee log; make',
                    f'MSG="{lost}"; git commit -m "$MSG"', f'export MSG="{lost}"',
                    f'git commit -m "$(cat <<EOF\nOn $(date)\n{lost}\nEOF\n)"',
                    f'time -p make bash NOTE="$(echo "{lost}")"',
                    f'sudo -n ls . "$(echo "{lost}")"',
                    f'just agent commit --message="{lost}"', f'make NOTE="{lost}"',
                    f'{{ echo "$(echo "{lost}")"; }} | tee log',
                    f'jira create --summary="{lost}"', f'make DESC="{lost}"',
                    f'echo "$(echo "{lost}")"; for one in a; do echo $one; done | xargs ls',
                    f'npm run watch -- --note "$(echo "{lost}")"',
                    f'time make bash NOTE="$(echo "{lost}")"',
                    f'make title="$(printf "{lost}")"', f'git grep -ne"FOO {lost}"',
                    f'echo "it\'s"\necho "{lost}"'):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=top)

    def test_too_many_commands_to_read(self):
        many = "sudo " + "git " * 60 + "-C 'my repo' checkout -- x"
        self.assertAsk(self.script, many, "could not read all")
        self.assertPass(self.script, "make note " + "git " * 60 + "'a b'")
        # What it can read after that still counts.
        self.assertDeny(self.script, f"{many}; sudo git -C 'my repo' checkout -- tracked.txt",
                        "tracked.txt", cwd=self.spaced())

    def test_a_text_that_is_not_read_to_its_end(self):
        lost = "git -C 'my repo' checkout -- tracked.txt"
        nested = lost
        for _ in range(6):
            nested = f"bash -c {shlex.quote(nested)}"
        for cmd in ("bash <<'EOF'\n" + "(( mask = 1 << 2 ))\n" * 200 + f"{lost}\nEOF", nested):
            with self.subTest(cmd[:40]):
                self.assertAsk(self.script, cmd, "could not read all")

    def test_a_text_without_a_space_in_a_word_is_no_reason_to_ask(self):
        text = 'git -C "$repo" remote add origin "$url"'
        for _ in range(6):
            text = f"bash -c {shlex.quote('echo ' + text)}"
        lines = "// it's `git -C \"$repo\" remote -v`\n" * 200
        page = "Don't worry: `git push origin \"my branch\"` is safe.\n" * 150
        words = "x = 'don\\'t'; run(['git', 'commit', '-m', 'clean up'])"
        prose = ("It's git, so \"a clean tree\" and clean code\n"
                 "Don't use git branch -d \"my branch\"")
        for cmd in (text, f"cat > n.md <<'EOF'\n{prose}\nEOF\nmake", f"python3 - <<'EOF'\n{words}\nEOF", f"node <<'EOF'\n{lines}EOF", f"cat > a.md <<'EOF'\n{page}EOF\nmake"):
            with self.subTest(cmd[:40]):
                self.assertPass(self.script, cmd)

    def test_a_long_line_that_cannot_be_read(self):
        top = self.spaced()
        for word in ("push ", "git ", "git push ", "git -c 'a b' "):
            with self.subTest(word):
                start = time.monotonic()
                self.assertDeny(self.script, f"node <<'EOF'\nit's git {word * 40000}\nEOF\n"
                                "git checkout -- tracked.txt", "tracked.txt", cwd=top / "my repo")
                self.assertLess(time.monotonic() - start, 15)

    def test_reading_has_a_time_limit(self):
        lines = "x=$(git -C 'a b' checkout ab cd ef gh\n" * 40000
        start = time.monotonic()
        self.assertAsk(self.script, f"python3 - <<'EOF'\n{lines}EOF")
        self.assertLess(time.monotonic() - start, 20)

    def test_it_answers_before_it_is_stopped(self):
        limit = re.search(r"^ANSWER_LIMIT = (\d+)$",
                          (self.script.parent / "git_guard.py").read_text(), re.M)[1]
        stopped = re.search(r"#: on: PreToolUse Bash (\d+)", (
            ROOT / "managed-files/hooks/git-guard/git-guard-pretooluse.sh").read_text())[1]
        self.assertLess(int(limit), int(stopped))
        code = ("import sys, time; sys.path.insert(0, sys.argv[1]); import git_guard; "
                "git_guard.ANSWER_LIMIT = 1; git_guard.decide = lambda _: time.sleep(30); "
                "git_guard.main()")
        # Where nobody waits for an ask, only a deny stops the command.
        for more, decision in (({}, "ask"), ({"hookEventName": "PreToolUse"}, "deny")):
            done = subprocess.run(
                [sys.executable, "-c", code, str(self.script.parent)], capture_output=True,
                input=json.dumps({**bash_payload("git status"), **more}).encode(), timeout=60,
                env=hook_env())
            given = json.loads(done.stdout)["hookSpecificOutput"]
            self.assertEqual(given["permissionDecision"], decision)
            self.assertIn("NOT checked", given["permissionDecisionReason"])

    def test_a_text_with_many_lines_that_cannot_be_read_is_read_in_time(self):
        lines = "// it's git\n" * 5000
        start = time.monotonic()
        self.assertPass(self.script, f"node <<'EOF'\n{lines}EOF")
        self.assertAsk(self.script, f"node <<'EOF'\n{lines}git reset --hard\nEOF")
        self.assertLess(time.monotonic() - start, 10)

    def test_a_trunk_after_another_branch_that_is_deleted(self):
        """Where nobody waits for an ask, only a routine step may ask."""
        for cmd, decision in (("git push origin --delete x", "ask"),
                              ("bash -c 'git push origin --delete x'", "ask"),
                              ("bash -c 'git push origin --delete x; "
                               "git push origin --delete main'", "deny")):
            with self.subTest(cmd):
                payload = {**bash_payload(cmd), "hookEventName": "PreToolUse"}
                given = run_guard(self.script, payload)
                self.assertEqual(given["hookSpecificOutput"]["permissionDecision"], decision)

    def test_what_was_done_in_a_repository_before_another_one(self):
        """The stash comes back, and the last command would discard what was in it."""
        repo, other = self.repo(), self.repo()
        (repo / "tracked.txt").write_text("changed\n")
        git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "stash", "-q")
        for between in ("", f"git -C {other} stash pop; ", f"git -C {other} reset x; "):
            with self.subTest(between):
                self.assertDeny(self.script, f"git stash pop; {between}git checkout .",
                                "tracked.txt", cwd=repo)

    def test_a_folder_with_a_space_that_is_only_mentioned(self):
        top = self.spaced()
        lost = "git -C 'my repo' checkout -- tracked.txt"
        for cmd in (f'echo "{lost}"', f'grep -rn "{lost}" docs', f'git commit -m "docs: {lost}"',
                    f'git -c user.name=a commit -m "docs: {lost}"',
                    f'sudo git -c user.name=a commit -m "docs: {lost}"',
                    f'env A=1 git --no-pager log --grep "{lost}"',
                    f'sudo git commit -m "docs: {lost}"', "sudo git -C 'my repo' status",
                    f'bash -c "echo {lost}"', f"make a  # {lost}",
                    "sudo git -C 'my repo' log --grep 'git reset x'"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=top)

    def test_a_url_and_a_folder_with_a_space(self):
        for cmd in ("sudo git -C 'my repo' remote set-url origin x:y",
                    "sudo git -C my\\ repo remote set-url origin x:y",
                    "sudo git -C 'a;b' remote set-url origin 'x y'",
                    "bash -c 'git -c \"user.name=A B\" remote set-url origin x:y'",
                    "sudo git -C '' remote set-url origin x:y"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "git -C /full/path")
        for cmd in ("sudo git -C '/srv/my repo' remote set-url origin x:y",
                    "bash -c 'git -C \"/srv/my repo\" remote set-url origin x:y'",
                    "sudo git -C 'my repo' remote -v"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd)

    def test_a_command_after_a_joined_line_in_a_text_is_still_found(self):
        dirty, clean = self.repo(), self.repo()
        (dirty / "tracked.txt").write_text("changed\n")
        for cmd, folder in (
                ("bash -c 'git submodule foreach \\\n  git reset --hard'", dirty),
                # Two backslashes are one character, and join nothing.
                (f"bash -c 'echo a\\\\\ncd {dirty}\ngit reset --hard'", clean)):
            with self.subTest(cmd):
                self.assertDeny(self.script, cmd, "tracked.txt", cwd=folder)

    def test_a_text_with_many_options_is_read_in_time(self):
        for option in ("-c", "--git-dir", "--bare"):
            with self.subTest(option):
                start = time.monotonic()
                self.assertPass(self.script, f"bash -c 'git {f'{option} ' * 3000}!'")
                self.assertLess(time.monotonic() - start, 10)
        start = time.monotonic()
        run_guard(self.script, bash_payload("sudo " + "git " * 12000 + "'a b'"))
        self.assertLess(time.monotonic() - start, 10)

    def test_push_mirror_trips(self):
        self.assertAsk(self.script, "git push --mirror origin")

    # Tier 1: reset --hard / checkout . / clean -f / forced checkout+switch
    # decide on `git status --porcelain` in the target repo, not the string.

    STATE_CHECKED = ("git reset --hard", "git reset --hard HEAD",
                     "git checkout .", "git checkout -- .",
                     "git checkout -f main", "git switch --discard-changes main",
                     "git clean -fd")

    def repo(self):
        repo = make_repo("git-guard-")
        self.addCleanup(shutil.rmtree, repo, ignore_errors=True)
        return repo

    def test_the_shell_rm_is_not_a_git_command(self):
        # `rm` where a program name goes is the shell's, not `git rm`, so a
        # force flag on it is no git op to check.
        repo = self.repo()
        for cmd in ("rm -rf /tmp/x",
                    "find /tmp/x -mindepth 1 -exec rm -rf {} +",
                    "gh pr view 1 --json state\nfind /tmp/x -exec rm -rf {} +",
                    "ls /tmp && rm -f /tmp/x",
                    "xargs rm -f < list.txt",
                    "sudo rm -rf /tmp/x"):
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, repo)),
                              cmd)

    def test_a_git_rm_spelled_without_git_still_asks(self):
        # A word before `rm` that is not a program launcher may be git
        # through a variable or alias, so it is still checked.
        repo = self.repo()
        # A backslash at the end of a line joins it with the next one.
        for cmd in ('"$g" rm -f tracked.txt', "$GIT rm -rf .",
                    '"$g" \\\nrm -f tracked.txt', "g \\\n  rm -f tracked.txt"):
            self.assertAsk(self.script, cmd, cwd=repo)

    def test_clean_tree_allows_silently(self):
        # The ship skill's `reset --hard origin/experimental` recovery after
        # `git branch <b>` has nothing to lose on a clean tree.
        repo = self.repo()
        for cmd in self.STATE_CHECKED:
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, repo)),
                              cmd)

    def test_dirty_tracked_denies_with_paths(self):
        repo = self.repo()
        (repo / "tracked.txt").write_text("changed\n")
        for cmd in self.STATE_CHECKED[:-1]:
            out = self.assertDeny(self.script, cmd, "tracked.txt", cwd=repo)
            self.assertIn("Ask the user",
                          out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_many_dirty_paths_still_denies(self):
        # The path listing is cut to 21 lines by `head`. With enough output
        # (long names, over ~4KB) head exits while grep is still writing,
        # grep takes SIGPIPE, and under `set -eo pipefail` the hook exited 141
        # instead of answering. A handful of short paths never reached it.
        repo = self.repo()
        names = [f"dirty-{index:03d}-" + "x" * 90 + ".txt" for index in range(120)]
        for dirty_name in names:
            (repo / dirty_name).write_text("a\n")
        git(repo, "add", ".")
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q",
            "-m", "many files")
        for dirty_name in names:
            (repo / dirty_name).write_text("b\n")
        for _ in range(3):  # the race is timing-dependent; the data is not
            out = self.assertDeny(self.script, "git reset --hard",
                                  "(120 dirty paths in all)", cwd=repo)
            reason = out["hookSpecificOutput"]["permissionDecisionReason"]
            self.assertIn("dirty-000-", reason)       # the listing's start
            self.assertNotIn("dirty-119-", reason)    # cut at 21 lines

    def test_a_long_command_is_checked_in_time(self):
        # Claude Code runs a command when the hook does not answer within its limit.
        repo = self.repo()
        text = "Run git status to see it; reset or clean the rest, and git log.\n" * 1500
        start = time.monotonic()
        self.assertPass(self.script, f"cat > notes.md <<'EOF'\n{text}EOF", cwd=repo)
        (repo / "tracked.txt").write_text("changed\n")
        self.assertDeny(self.script, f"cat > notes.md <<'EOF'\n{text}EOF\ngit reset --hard",
                        "tracked.txt", cwd=repo)
        self.assertLess(time.monotonic() - start, 30)

    def test_a_command_that_takes_too_long_to_check_asks(self):
        repo = self.repo()
        hurried = self.changed_guard("TIME_LIMIT = 20", "TIME_LIMIT = 0")
        self.assertAsk(hurried, "git status; git reset --hard", "too long to check", cwd=repo)
        self.assertPass(hurried, "git status; git add x", cwd=repo)

    def changed_guard(self, old, new):
        """The hook in a folder of its own, with a change in git_guard.py."""
        folder = pathlib.Path(tempfile.mkdtemp(prefix="git-guard-changed-"))
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        for name in (self.script.name, "git_guard.py", "shell_vars.py", "heredoc_data.py"):
            shutil.copy(HOOKS / name, folder)
        text = (folder / "git_guard.py").read_text()
        self.assertIn(old, text)
        (folder / "git_guard.py").write_text(text.replace(old, new))
        return folder / self.script.name

    def test_an_error_inside_the_guard_asks(self):
        broken = self.changed_guard("def decide(payload):", "def decide(payload):\n    1 / 0")
        self.assertAsk(broken, "git status", "ZeroDivisionError")
        # Far more than Python follows into each other.
        self.assertAsk(self.script, "git reset --hard " + '"$(' * 3000 + ')"' * 3000)

    def test_a_clean_that_needs_no_force_asks(self):
        self.assertAsk(self.script, "git -c clean.requireForce=false clean", cwd=self.repo())

    def test_a_dry_run_discards_nothing(self):
        repo = self.dirty_repo()
        (repo / "new.txt").write_text("x\n")
        for cmd in ("git clean -nfd", "git clean -f --dry-run", "git rm -n -f tracked.txt"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)

    def test_a_guard_that_fails_says_so(self):
        broken = self.changed_guard("def main():", "def main():\n    raise SystemExit(3)\n\n\ndef other():")
        self.assertIn("NOT checked", run_guard(broken, bash_payload("git status"))[
            "systemMessage"])

    def test_what_only_prints_or_searches_is_no_git_command(self):
        repo = self.dirty_repo()
        for cmd in ('grep -rn "git reset --hard" docs', "rg 'git push --force' | head -5",
                    "echo git reset --hard", 'printf "%s" "git stash drop"',
                    'git log --grep "stash drop"', "git grep -n restore .",
                    'git commit -m "say why git reset --hard is denied"',
                    "git commit -m 'fix: a; git reset --hard; b'",
                    "cat > notes.md <<'EOF'\ngit reset --hard\nEOF",
                    'gh pr create --title x --body "asks before git push --force"',
                    "git status # and not git reset --hard",
                    # How Claude Code writes the message of a commit.
                    "git add x && git commit -m \"$(cat <<'EOF'\nfix: ask first\n\n"
                    "It's (now) checked before git reset --hard; git checkout .\nEOF\n)\"",
                    "gh pr create --title x --body \"$(cat <<-\\EOF\n\tgit reset --hard\n"
                    "\tEOF\n\t)\""):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)

    def test_what_can_run_the_text_makes_it_a_command_again(self):
        repo = self.dirty_repo()
        for cmd in ('echo "git reset --hard" | bash',
                    "cat > do.sh <<'EOF'\ngit reset --hard\nEOF\nbash do.sh",
                    "cat <<EOF\n$(git reset --hard)\nEOF", "echo `git reset --hard`",
                    'echo "$(git reset --hard)"', "cat <(git reset --hard)",
                    "x=$(git reset --hard)", 'eval "git reset --hard"',
                    "printf tracked.txt | xargs git checkout --",
                    'git submodule foreach "git reset --hard"',
                    'git rebase --exec "git reset --hard" main',
                    "python3 -c \"import os; os.system('git reset --hard')\"",
                    "grep '$(' x; git reset --hard", "echo ${x:-$(git reset --hard)}",
                    "git commit -m \"$(cat <<EOF\n$(git reset --hard)\nEOF\n)\"",
                    "git commit -m \"$(cat <<'EOF'\nx\nEOF\ngit reset --hard)\"",
                    "echo \"$(cat <<'EOF'\ngit reset --hard\nEOF\n)\" | bash",
                    # A quote that ends later than it seems hides nothing.
                    "echo $'a\\'b'; git reset --hard; echo it\\'s",
                    "echo $(echo $'a\\'b'); git reset --hard; echo it\\'s",
                    "echo \"${x:-it's}\"; git reset --hard; echo 'x'",
                    "echo $(echo a # it's\n); git reset --hard; echo 'x'",
                    "echo \"$(cat <<'EOF'\nit's\nEOF\n)\"; git reset --hard; echo 'x'"):
            with self.subTest(cmd):
                out = run_guard(self.script, bash_payload(cmd, repo))
                self.assertIn((out or {}).get("hookSpecificOutput", {}).get(
                    "permissionDecision"), ("ask", "deny"))

    def test_words_are_read_as_the_shell_reads_them(self):
        clean, dirty = self.repo(), self.dirty_repo()
        spaced = dirty.with_name(dirty.name + " x")
        dirty.rename(spaced)
        self.addCleanup(shutil.rmtree, spaced, ignore_errors=True)
        for cmd in ("git reset \\\n  --hard", "git reset --hard # a note", "\\git reset --hard",
                    "git reset --ha''rd", 'git "reset" "--hard"', "git checkout 'tracked.txt'",
                    "git checkout -- 'no such' tracked.txt"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=clean)
                self.assertDeny(self.script, cmd, "tracked.txt", cwd=spaced)
        for cmd in (f"git -C '{spaced}' reset --hard", f'cd "{spaced}" && git checkout .'):
            with self.subTest(cmd):
                self.assertDeny(self.script, cmd, "tracked.txt", cwd=clean)
                self.assertPass(self.script, cmd.replace(str(spaced), str(clean)), cwd=spaced)

    def test_a_text_that_has_no_end_asks(self):
        repo = self.repo()
        for cmd in ("git reset --hard 'x", 'git reset --hard "$(x"', "git reset --hard <<EOF\nx",
                    "git reset --hard ${x", "git reset --hard `x"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, cwd=repo)
        for cmd in ("git status 'x", "git log <<EOF\nx"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)

    def test_untracked_only(self):
        # reset --hard leaves untracked files alone (-uno); clean deletes
        # exactly them.
        repo = self.repo()
        (repo / "scratch.txt").write_text("x\n")
        self.assertIsNone(run_guard(self.script,
                                    bash_payload("git reset --hard", repo)))
        self.assertDeny(self.script, "git clean -fd", "scratch.txt", cwd=repo)

    def test_clean_ignores_tracked_changes(self):
        repo = self.repo()
        (repo / "tracked.txt").write_text("changed\n")
        self.assertIsNone(run_guard(self.script,
                                    bash_payload("git clean -f", repo)))

    def test_clean_x_counts_ignored(self):
        repo = self.repo()
        (repo / ".gitignore").write_text("result\n")
        git(repo, "add", ".gitignore")
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit",
            "-q", "-m", "ignore")
        (repo / "result").write_text("x\n")
        self.assertIsNone(run_guard(self.script,
                                    bash_payload("git clean -fd", repo)))
        self.assertDeny(self.script, "git clean -fdx", "result", cwd=repo)

    def test_git_C_and_cd_pick_the_repo(self):
        # The payload cwd is clean; the command targets the dirty repo.
        clean, dirty = self.repo(), self.repo()
        (dirty / "tracked.txt").write_text("changed\n")
        self.assertDeny(self.script, f"git -C {dirty} reset --hard", cwd=clean)
        self.assertDeny(self.script, f"cd {dirty} && git reset --hard",
                        cwd=clean)
        self.assertIsNone(run_guard(self.script, bash_payload(
            f"git -C {clean} reset --hard", dirty)))

    def test_unmodeled_shapes_never_allow_silently(self):
        # Shapes outside the plain cd/git grammar: the target repo is
        # unknown, and unknown is not clean, so each must at least ask.
        # The dirty repo's path holds a space, so `cd '<path>'` is one of
        # the shapes the bare-cd regex can't read.
        clean, dirty = self.repo(), self.repo()
        (dirty / "tracked.txt").write_text("changed\n")
        spaced = dirty.parent / f"{dirty.name} sp"
        dirty.rename(spaced)
        self.addCleanup(shutil.rmtree, spaced, ignore_errors=True)
        for cmd in (
            f"(cd '{spaced}' && git reset --hard)",
            f"{{ cd '{spaced}'; git reset --hard; }}",
            f"cd '{spaced}' && git reset --hard",
            f"git --git-dir='{spaced}/.git' --work-tree='{spaced}' reset --hard",
            f"git -c core.x=y -C '{spaced}' reset --hard",
            f"git -C='{spaced}' reset --hard",
            f"pushd '{spaced}'; git reset --hard",
            "bash -c 'git reset --hard'",
            f"sh -c \"cd '{spaced}' && git reset --hard\"",
            f"GIT_DIR='{spaced}/.git' git reset --hard",
            # More shapes outside the grammar.
            f"cd '{spaced}' & git reset --hard",
            f"if true; then cd '{spaced}' && git reset --hard; fi",
            f"if cd '{spaced}'; then git reset --hard; fi",
            f"for x in 1; do cd '{spaced}'; git reset --hard; done",
            f"cd '{spaced}'; \\git reset --hard",
            f"cd '{spaced}'; /usr/bin/git reset --hard",
            f"g=git; cd '{spaced}'; $g reset --hard",
            f"cd '{spaced}'; $(which git) reset --hard",
            f"alias g=git; cd '{spaced}'; g reset --hard",
            # A shell-option line is plain, but it does not make a later
            # unreadable cd readable, and a set that carries more than
            # option flags is outside the grammar.
            f"set -e\ncd '{spaced}'\ngit reset --hard",
            f"set -e $(cd '{spaced}'); git reset --hard",
            f"set -- '{spaced}'; cd \"$1\"; git reset --hard",
        ):
            out = run_guard(self.script, bash_payload(cmd, clean))
            decision = (out or {}).get("hookSpecificOutput", {}).get(
                "permissionDecision")
            self.assertIn(decision, ("ask", "deny"),
                          f"allowed silently: {cmd!r}\nstdout was: {out}")
        # git takes a unique prefix of --hard; the dirty tree must still deny.
        self.assertDeny(self.script, "git reset --har", "tracked.txt",
                        cwd=spaced)

    def test_plain_shapes_on_clean_tree_still_pass(self):
        # What the list of plain shapes is for passes without a message.
        repo = self.repo()
        for cmd in ("git reset --hard origin/experimental",
                    f"cd {repo} && git reset --hard",
                    "git fetch origin && git reset --hard origin/experimental",
                    f"git -C {repo} checkout -- .",
                    "git status --short\ngit reset --hard HEAD~0",
                    # `set -e` comes first in a multi-step
                    # command; a shell-option line does not move the repo
                    "set -e\ngit reset --hard origin/experimental",
                    f"set -euo pipefail\ncd {repo}\ngit reset --hard",
                    "set -o pipefail; git status; git checkout -- .",
                    "set -e && set +x && git reset --hard"):
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, repo)),
                              cmd)

    def test_unresolvable_dir_asks(self):
        # `cd "$W"` can't be resolved without running the shell: unknown is
        # not clean, so it falls back to the ask.
        self.assertAsk(self.script, 'cd "$W" && git reset --hard',
                       "git status --short", cwd=self.repo())

    def test_a_leading_assignment_is_followed(self):
        # shell_vars.py: a plain path the command assigns at its start is
        # the repo the shell uses, so the guard checks that repo.
        clean, dirty = self.repo(), self.repo()
        (dirty / "tracked.txt").write_text("changed\n")
        for cmd in (f"set -e\nrepo={clean}\ngit -C \"$repo\" checkout -- .",
                    f"repo={clean}; git -C $repo reset --hard",
                    f"top={clean.parent}\nrepo=$top/{clean.name}\n"
                    f"git -C ${{repo}} clean -fd"):
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, dirty)),
                              cmd)
        self.assertDeny(self.script,
                        f"repo={dirty}\ngit -C \"$repo\" reset --hard",
                        "tracked.txt", cwd=clean)

    def test_an_assignment_that_is_not_certain_still_asks(self):
        # Each shape leaves the variable's value open (rebound, assigned
        # later, uppercase, single-quoted use, a heredoc), so the
        # command's repo stays unknown and the guard asks or denies.
        clean, dirty = self.repo(), self.repo()
        (dirty / "tracked.txt").write_text("changed\n")
        for cmd in (
                f"repo={clean}; repo={dirty}x; git -C $repo reset --hard",
                f"repo={clean}; for repo in {dirty}; do git -C $repo reset --hard; done",
                f"cd {clean}; repo={clean}; git -C $repo reset --hard",
                f"REPO={clean}; git -C $REPO reset --hard",
                f"repo={clean}; bash -c 'git -C $repo reset --hard'",
                f"repo={clean}; bash <<'EOF'\ngit -C $repo reset --hard\nEOF",
                f"repo={clean}; unset repo; git -C $repo reset --hard",
                f"repo=$(echo {clean}); git -C $repo reset --hard",
                f"repo={clean} git -C $repo reset --hard"):
            out = run_guard(self.script, bash_payload(cmd, dirty))
            decision = (out or {}).get("hookSpecificOutput", {}).get(
                "permissionDecision")
            self.assertIn(decision, ("ask", "deny"),
                          f"allowed silently: {cmd!r}\nstdout was: {out}")

    def test_a_commit_message_quoting_a_discarding_command_passes(self):
        # heredoc_data.py: the body of a heredoc only a commit-message
        # reader reads is a message. A commit's tree is dirty, so reading
        # the message as a command would deny the commit.
        repo = self.repo()
        (repo / "tracked.txt").write_text("changed\n")
        message = "fix: stop asking\n\nThe guard asked on git reset --hard and git checkout -- .\n"
        for opener in ("just agent commit -- tracked.txt <<'EOF'",
                       "git commit -F - -- tracked.txt <<'EOF'",
                       "git -C . commit --file=- <<\"EOF\"",
                       "just agent commit -- tracked.txt <<'EOF' || exit 1"):
            cmd = f"{opener}\n{message}EOF"
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, repo)),
                              cmd)

    def test_exit_after_a_heredoc_runs_nothing_of_it(self):
        write = "cat > x.md <<'EOF'\nDocs for `git push -f` here.\nEOF\n"
        for tail in ("cd . || exit 1", "cd . || exit", "exit 0"):
            with self.subTest(tail):
                self.assertPass(self.script, write + tail)
        # A program that can run the file still makes the guard read the text.
        for tail in ("bash x.md", "bash x.md || exit 1", "cd . || exit 1\n./x.md",
                     "exit $(git push -f)"):
            with self.subTest(tail):
                self.assertAsk(self.script, write + tail, "force push")
        body = "<<'EOF' {}|| exit 1\ngit push -f\nEOF"
        for cmd in ("cat " + body.format("> >(sh) "), "tee >(bash) " + body.format(""),
                    write + "git rebase --exec 'sh x.md' main || exit 1",
                    write + "git commit -m x || exit 1",
                    "{ echo 'git push -f'; exit; } | sh",
                    "cat <<'EOF' | bash || exit 1\ngit push -f\nEOF"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "force push")

    def test_a_heredoc_that_a_substitution_or_git_can_run_is_read(self):
        body = "<<'EOF'{}\ngit push -f\nEOF"
        write = "cat > x.sh " + body.format("") + "\n"
        for cmd in ("cat " + body.format(" > >(sh)"), "tee >(bash) " + body.format(""),
                    write + "git rebase --exec 'sh x.sh' main",
                    write + "git rebase -x ./x.sh main",
                    write + "git submodule foreach 'sh ../x.sh'",
                    write + "git bisect run ./x.sh",
                    write + "git -c alias.z='!sh x.sh' z",
                    write + "git config alias.z '!sh x.sh' && git z",
                    "cat > .git/hooks/pre-commit " + body.format("") + "\ngit commit -m x",
                    "cat > .husky/pre-commit " + body.format("") + "\ngit commit -m x",
                    "cat > ~/.gitconfig " + body.format("") + "\ngit status",
                    "cd .git/hooks && cat > pre-commit " + body.format("") + "\ngit commit -m x",
                    write + "git fetch --upload-pack=./x.sh origin",
                    write + "git push --receive-pack=./x.sh",
                    write + "git grep -O./x.sh foo",
                    write + "git ls-remote --upload-pack=./x.sh .",
                    write + "git clone -u ./x.sh . ../clone",
                    write + "git pull --upload-pack=./x.sh",
                    write + "git rebase main",
                    write + "git some-alias"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "force push")
        for tail in ("git add x.sh && git commit -m x", "git commit -F x.sh", "git status",
                     "git --no-pager diff --stat", "git log -1 && git push -u origin feat/x",
                     "git switch -c feat/x && git add x.sh", "ls .agents/hooks && git status"):
            with self.subTest(tail):
                self.assertPass(self.script, write + tail)

    def test_a_substitution_that_can_run_a_written_heredoc_makes_it_read(self):
        write = "cat > x.sh <<'EOF'\ngit push -f\nEOF\n"
        for tail in ('echo "$(bash x.sh)"', "echo $(sh x.sh)", "echo `./x.sh`", "cat <(sh x.sh)",
                     'echo "$(git rebase -x ./x.sh main 2>&1)"',
                     """gh pr create --body "$(git submodule foreach 'sh ../x.sh')\"""",
                     'echo "$(echo "$(bash x.sh)")"', 'echo "${name:-$(bash x.sh)}"',
                     "cat <<END\n$(bash x.sh)\nEND", "cd \"$(bash x.sh)\""):
            with self.subTest(tail):
                self.assertAsk(self.script, write + tail, "force push")
        for tail in ("echo `(bash x.sh)`", "cat <((sh x.sh))", 'echo "$((bash x.sh) && (true))"',
                     'echo "$((sh x.sh); (true))"', "echo `echo \\`bash x.sh\\``",
                     "cat ${name:-<(bash x.sh)}"):
            with self.subTest(tail):
                self.assertAsk(self.script, write + tail, "force push")
        for tail in ('echo "$(date)"', 'cd "$(git rev-parse --show-toplevel)"',
                     'echo "${HOME}/x" "$((1 + 2))"', "cat <<END\n$(git log -1)\nEND",
                     "git commit -m \"$(cat <<'MSG'\nfix: a thing\nMSG\n)\""):
            with self.subTest(tail):
                self.assertPass(self.script, write + tail)

    def test_a_line_that_runs_nothing_of_a_written_heredoc_stays_silent(self):
        write = "cat > x.sh <<'EOF'\ngit push -f\nEOF\n"
        for tail in ("git merge-base main HEAD", "git ls-tree HEAD", "git cat-file -p HEAD",
                     "git show-ref", "git for-each-ref", "git reflog", "git symbolic-ref HEAD",
                     "git remote -v", "git remote get-url origin", "git worktree list",
                     'echo "$(< x.sh)"', "ls .git/hooks 2>/dev/null; git status",
                     "echo 'see the hooks' > notes.txt && git add notes.txt",
                     "echo https://example.com/o/r.git > url.txt && git status",
                     "cd . || return 1", "cd . || :"):
            with self.subTest(tail):
                self.assertPass(self.script, write + tail)
        for tail in ("git remote update", "git remote -v update", "git worktree add ../new",
                     'echo "$(< x.sh; bash x.sh)"', 'echo "$(bash < x.sh)"',
                     'cd . || : "$(bash x.sh)"', "cd . || return 1\nbash x.sh"):
            with self.subTest(tail):
                self.assertAsk(self.script, write + tail, "force push")

    def test_a_read_and_a_git_command_in_one_substitution_are_judged(self):
        self.assertAsk(self.script, 'echo "$(git rev-parse HEAD; < x)" && git push -f',
                       "force push")

    def test_a_write_and_a_git_command_at_different_depths_are_seen(self):
        write = "cat > x.sh <<'EOF'\ngit push -f\nEOF\n"
        for tail in ('echo "$(cat x.sh > .git/hooks/pre-commit)" > log; git commit -m x',
                     'echo "$(cat x.sh > .git/hooks/pre-commit)"; git commit -m x',
                     'cat x.sh > .git/hooks/pre-commit; echo "$(git commit -m x)"'):
            with self.subTest(tail):
                self.assertAsk(self.script, write + tail, "force push")

    def test_each_way_to_write_a_file_that_git_runs_is_seen(self):
        body = " <<'EOF'\ngit push -f\nEOF\ngit commit -m x"
        for start in ("cat > .git/hooks/pre-commit", "cat >> .git/hooks/pre-commit",
                      "cat >| ~/.gitconfig", "cat &> .husky/pre-commit",
                      "tee .git/hooks/pre-commit", "uniq - .git/hooks/pre-commit",
                      'cat > "$(git rev-parse --git-path hooks)/pre-commit"',
                      "cd .git/hooks && cat > pre-commit"):
            with self.subTest(start):
                self.assertAsk(self.script, start + body, "force push")

    def test_a_heredoc_that_may_run_still_denies(self):
        # A heredoc that feeds anything but a message reader, or a reader
        # line with more on it, is read as before.
        repo = self.repo()
        (repo / "tracked.txt").write_text("changed\n")
        body = "git reset --hard\n"
        for opener in ("bash <<'EOF'",
                       "python3 - <<'EOF'",
                       "just agent commit -- x <<'EOF' | bash",
                       "cat <<'EOF' | bash",
                       "git commit -F - <<'EOF'; bash <<'MORE'",
                       "git commit -m x <<'EOF'"):
            cmd = f"{opener}\n{body}EOF"
            out = run_guard(self.script, bash_payload(cmd, repo))
            decision = (out or {}).get("hookSpecificOutput", {}).get(
                "permissionDecision")
            self.assertIn(decision, ("ask", "deny"),
                          f"allowed silently: {cmd!r}\nstdout was: {out}")
        # After a message heredoc ends, the next line is a command again.
        self.assertDeny(self.script,
                        "just agent commit -- x <<'EOF'\nmsg\nEOF\n"
                        "git reset --hard", "tracked.txt", cwd=repo)

    def test_not_a_repo_asks(self):
        directory = pathlib.Path(tempfile.mkdtemp(prefix="git-guard-norepo-"))
        self.addCleanup(shutil.rmtree, directory, ignore_errors=True)
        self.assertAsk(self.script, "git reset --hard", cwd=directory)

    def test_deny_outranks_ask(self):
        repo = self.repo()
        (repo / "tracked.txt").write_text("changed\n")
        self.assertDeny(self.script,
                        "git reset --hard && git push -f origin x", cwd=repo)

    def test_clean_tree_still_asks_for_other_patterns(self):
        # Allowing the reset must not swallow a force push later in the line.
        self.assertAsk(self.script,
                       "git reset --hard && git push -f origin x",
                       cwd=self.repo())

    def test_inherited_git_dir_ignored(self):
        # An inherited GIT_DIR retargets git. The hook
        # clears it, so the status is the target repo's, not GIT_DIR's.
        clean, dirty = self.repo(), self.repo()
        (dirty / "tracked.txt").write_text("changed\n")
        env = {**os.environ, "GIT_DIR": str(clean / ".git")}
        rc, out = run_hook_raw(self.script,
                               bash_payload("git reset --hard", dirty), env)
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["hookSpecificOutput"]
                         ["permissionDecision"], "deny")

    def test_inherited_git_dir_on_clean_tree_asks(self):
        # The command inherits GIT_DIR and acts on the repo it names, so a
        # clean status elsewhere doesn't verify it.
        repo = self.repo()
        for var in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            env = {**os.environ, var: str(repo / ".git")}
            rc, out = run_hook_raw(self.script,
                                   bash_payload("git reset --hard", repo), env)
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)["hookSpecificOutput"]
                             ["permissionDecision"], "ask", var)
            # Commands with nothing to discard stay silent.
            rc, out = run_hook_raw(self.script,
                                   bash_payload("git status", repo), env)
            self.assertEqual((rc, out.strip()), (0, ""), var)

    # Path-scoped tier 1: checkout [<tree-ish>] [--] <paths>, rm -f.

    def dirty_repo(self):
        """Repo with tracked.txt modified and a clean second file, other.txt."""
        repo = self.repo()
        (repo / "other.txt").write_text("o\n")
        git(repo, "add", "other.txt")
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit",
            "-q", "-m", "other")
        (repo / "tracked.txt").write_text("changed\n")
        return repo

    def test_checkout_paths_on_dirty_path_denies(self):
        repo = self.dirty_repo()
        for cmd in ("git checkout -- tracked.txt",
                    "git checkout HEAD -- tracked.txt",
                    "git checkout HEAD tracked.txt",
                    "git checkout tracked.txt other.txt",
                    "git checkout --theirs tracked.txt",
                    "git checkout -- ./", "git checkout -- :/",
                    "git checkout main .", "git checkout main -- .",
                    "git rm -f tracked.txt", "git rm -rf .",
                    "git rm --force -- tracked.txt"):
            self.assertDeny(self.script, cmd, "tracked.txt", cwd=repo)

    def test_checkout_paths_on_clean_path_passes(self):
        # Another file being dirty doesn't block discarding a clean one.
        repo = self.dirty_repo()
        for cmd in ("git checkout -- other.txt",
                    "git checkout HEAD -- other.txt",
                    "git checkout main other.txt",
                    "git rm -f other.txt"):
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, repo)),
                              cmd)

    def test_checkout_paths_unplain_pathspec_checks_whole_tree(self):
        repo = self.dirty_repo()
        self.assertDeny(self.script, "git checkout -- *", "tracked.txt",
                        cwd=repo)
        # Clean tree: still not a silent allow, since `*` is outside the
        # plain grammar.
        self.assertAsk(self.script, "git checkout -- *", cwd=self.repo())

    def test_checkout_from_treeish_counts_overwritten_untracked(self):
        # An untracked file that exists in the tree-ish is overwritten; one
        # that doesn't is left alone.
        repo = self.repo()
        git(repo, "checkout", "-q", "-b", "side")
        (repo / "new.txt").write_text("side\n")
        git(repo, "add", "new.txt")
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit",
            "-q", "-m", "side")
        git(repo, "checkout", "-q", "main")
        (repo / "new.txt").write_text("mine\n")
        self.assertDeny(self.script, "git checkout side -- new.txt",
                        "new.txt", cwd=repo)
        self.assertDeny(self.script, "git checkout side .", "new.txt", cwd=repo)
        self.assertIsNone(run_guard(self.script, bash_payload(
            "git checkout side -- tracked.txt", repo)))

    # What the command itself does before it discards something.

    def commit(self, repo, text):
        (repo / "tracked.txt").write_text(text)
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qam", text)

    def stash(self, repo):
        (repo / "tracked.txt").write_text("stashed work\n")
        (repo / "new.txt").write_text("new\n")
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "stash", "-qu")

    def test_a_stash_that_comes_back_first_counts_as_changes(self):
        repo = self.repo()
        self.stash(repo)
        for cmd in ("git stash pop && git reset --hard", "git stash pop; git checkout .",
                    "git stash pop --index\ngit checkout -- tracked.txt",
                    "git stash branch again && git reset --hard",
                    "git stash pop 0 && git restore tracked.txt"):
            with self.subTest(cmd):
                self.assertDeny(self.script, cmd, "tracked.txt", cwd=repo)
        self.assertDeny(self.script, "git stash pop && git clean -f", "new.txt", cwd=repo)

    def test_a_stash_that_the_command_does_not_discard(self):
        repo = self.repo()
        self.assertPass(self.script, "git stash pop; git reset --hard", cwd=repo)
        self.stash(repo)
        for cmd in ("git stash pop", "git reset --hard && git stash pop",
                    "git stash apply && git reset --hard", "git stash list; git checkout .",
                    "git stash pop && git checkout -- other.txt"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)

    def test_a_reset_that_leaves_commits_in_no_branch_asks(self):
        repo = self.repo()
        self.commit(repo, "b\n")
        self.commit(repo, "c\n")
        for cmd in ("git reset --hard HEAD~2", "git reset --hard HEAD~1",
                    f"git -C {repo} reset -q --hard HEAD~2", "git reset --hard HEAD~2 --",
                    "git reset HEAD~2 && git reset --hard",
                    "git reset --soft HEAD~2; git checkout -f"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "in no other branch", cwd=repo)
        # A dirty tree is still the stronger reason.
        (repo / "tracked.txt").write_text("changed\n")
        self.assertDeny(self.script, "git reset --hard HEAD~2", cwd=repo)

    def test_a_reset_to_where_the_commits_stay(self):
        repo = self.repo()
        self.commit(repo, "b\n")
        for cmd in ("git reset --hard", "git reset --hard HEAD", "git reset --hard main",
                    "git reset HEAD~1", "git reset --soft HEAD~1"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)
        for name in ("refs/heads/keep", "refs/remotes/origin/main", "refs/tags/v1"):
            with self.subTest(name):
                git(repo, "update-ref", name, "HEAD")
                self.assertPass(self.script, "git reset --hard HEAD~1", cwd=repo)
                git(repo, "update-ref", "-d", name)
        self.assertAsk(self.script, "git reset --hard HEAD~1", cwd=repo)

    def test_a_reset_after_a_switch_is_about_the_other_branch(self):
        repo = self.repo()
        git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
        git(repo, "switch", "-qc", "feature")
        self.commit(repo, "only here\n")
        for cmd in ("git switch main && git reset --hard origin/main",
                    "git checkout -q main; git reset --hard origin/main",
                    "git switch -c again && git reset --hard origin/main"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)
        self.assertAsk(self.script, "git reset --hard origin/main", "feature", cwd=repo)
        git(repo, "switch", "-q", "main")
        self.assertAsk(self.script,
                       "git switch feature && git reset --hard origin/main", "feature",
                       cwd=repo)
        # `HEAD~1` is counted from the branch that is checked out by then.
        self.assertAsk(self.script, "git switch feature && git reset --hard HEAD~1",
                       "feature", cwd=repo)

    def test_a_dot_is_the_folder_that_the_command_runs_in(self):
        repo = self.repo()
        (repo / "sub").mkdir()
        (repo / "sub/inner.txt").write_text("a\n")
        git(repo, "add", "-A")
        self.commit(repo, "b\n")
        (repo / "tracked.txt").write_text("changed\n")
        for cmd in ("cd sub && git checkout .", "git -C sub checkout -- ."):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)
        self.assertDeny(self.script, "cd sub && git checkout . ../tracked.txt",
                        "tracked.txt", cwd=repo)
        (repo / "sub/inner.txt").write_text("changed\n")
        self.assertDeny(self.script, "cd sub && git checkout .", "sub/inner.txt", cwd=repo)

    def test_clean_counts_only_what_it_would_delete(self):
        repo = self.repo()
        (repo / ".gitignore").write_text("*.log\nbuild/\n")
        git(repo, "add", ".gitignore")
        self.commit(repo, "b\n")
        (repo / "mine.txt").write_text("x\n")
        (repo / "new").mkdir()
        (repo / "new/one.txt").write_text("x\n")
        # -X deletes only ignored files, and there are none.
        self.assertPass(self.script, "git clean -fdX", cwd=repo)
        (repo / "build").mkdir()
        (repo / "build/out").write_text("x\n")
        (repo / "a.log").write_text("x\n")
        for cmd, named, others in (
                ("git clean -fdX", ["build/", "a.log"], ["mine.txt"]),
                ("git clean -fd new", ["new/"], ["mine.txt"]),
                ("git clean -fdx -- build", ["build/"], ["mine.txt", "a.log"]),
                ("git clean -fd", ["new/", "mine.txt"], ["a.log"]),
                ("git clean -fd -e new", ["mine.txt"], []),
                ("git clean -fdx", ["new/", "mine.txt", "a.log", "build/"], [])):
            with self.subTest(cmd):
                reason = self.assertDeny(self.script, cmd, cwd=repo)[
                    "hookSpecificOutput"]["permissionDecisionReason"]
                for name in named:
                    self.assertIn(f" {name}\n", reason)
                for name in others:
                    self.assertNotIn(name, reason)
        self.assertPass(self.script, "git clean -fd build", cwd=repo)

    def test_mv_with_force_counts_what_it_overwrites(self):
        repo = self.repo()
        for name in ("other.txt", "sub/tracked.txt"):
            (repo / name).parent.mkdir(exist_ok=True)
            (repo / name).write_text("a\n")
        git(repo, "add", "-A")
        self.commit(repo, "b\n")
        for cmd in ("git mv -f tracked.txt other.txt", "git mv --force tracked.txt sub"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)
        # What moves keeps its changes.
        (repo / "tracked.txt").write_text("changed\n")
        self.assertPass(self.script, "git mv -f tracked.txt other.txt", cwd=repo)
        (repo / "other.txt").write_text("changed\n")
        (repo / "sub/tracked.txt").write_text("changed\n")
        (repo / "new.txt").write_text("x\n")
        for cmd, name in (("git mv -f tracked.txt other.txt", "other.txt"),
                          ("git mv -fv tracked.txt new.txt", "new.txt"),
                          ("git mv --force tracked.txt sub/", "sub/tracked.txt")):
            with self.subTest(cmd):
                self.assertDeny(self.script, cmd, name, cwd=repo)
        for cmd in ("git mv tracked.txt other.txt", "git mv -n -f tracked.txt other.txt"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)

    def test_update_ref_of_a_branch_that_exists_asks(self):
        repo = self.repo()
        git(repo, "branch", "there")
        for cmd in ("git update-ref refs/heads/there HEAD",
                    "git update-ref -m why refs/heads/there HEAD"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "there", cwd=repo)
        for cmd in ("git update-ref refs/heads/new HEAD", "git update-ref refs/keep/x HEAD"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)

    def test_checkout_index_with_force_counts_as_a_discard(self):
        repo = self.repo()
        self.assertPass(self.script, "git checkout-index -f -a", cwd=repo)
        (repo / "tracked.txt").write_text("changed\n")
        self.assertDeny(self.script, "git checkout-index -f -a", "tracked.txt", cwd=repo)
        self.assertPass(self.script, "git checkout-index -a", cwd=repo)

    def test_branch_reset_existing_asks(self):
        repo = self.repo()
        git(repo, "branch", "other")
        for cmd in ("git checkout -B other", "git checkout -B other main",
                    "git switch -C other", "git switch --force-create other",
                    f"git -C {repo} switch -C other"):
            self.assertAsk(self.script, cmd, "already exists", cwd=repo)
        for cmd in ("git checkout -B fresh", "git switch -C fresh main"):
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, repo)),
                              cmd)
        # Repo unknown: can't tell, so ask.
        self.assertAsk(self.script, 'cd "$W" && git checkout -B fresh', cwd=repo)

    def test_a_branch_name_attached_to_the_option_asks(self):
        repo = self.repo()
        git(repo, "branch", "other")
        for cmd in ("git checkout -Bother", "git checkout -Bother main", "git checkout -qBother",
                    "git switch -Cother", "git switch -qCother main",
                    "git switch --force-create=other", "git switch --force-c other"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "already exists", cwd=repo)
        # After `-b` or `-c`, the rest of the word is the name of a new branch.
        for cmd in ("git checkout -Bfresh", "git switch -Cfresh", "git checkout -bBother",
                    "git switch -cCother", "git switch --force-create=fresh"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)

    def test_worktree_add_that_resets_a_branch_asks(self):
        repo = self.repo()
        git(repo, "branch", "other")
        for cmd in ("git worktree add -B other ../new", "git worktree add -Bother ../new",
                    "git worktree add -fB other ../new main"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "already exists", cwd=repo)
        for cmd in ("git worktree add -B fresh ../new", "git worktree add -b other ../new",
                    "git worktree add ../new other"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)

    def test_worktree_add_in_a_line_that_is_not_read_to_the_end_asks(self):
        repo = self.repo()
        git(repo, "branch", "other")
        self.assertAsk(self.script, "git -c 'user.name=a b' worktree add -B other ../new \"",
                       cwd=repo)

    def test_a_path_that_looks_like_the_option_is_a_path(self):
        repo = self.repo()
        git(repo, "branch", "other")
        self.assertPass(self.script, "git checkout main -- -Bother", cwd=repo)

    def test_update_ref_that_reads_its_input_asks(self):
        for cmd in ("git update-ref --stdin <<'EOF'\ndelete refs/heads/x\nEOF",
                    "git update-ref --stdin < refs.txt", "git update-ref -z --stdin",
                    "printf 'delete refs/heads/x\\n' | git update-ref --stdin",
                    "bash -c 'git update-ref --stdin < refs.txt'"):
            with self.subTest(cmd):
                self.assertAsk(self.script, cmd, "update-ref --stdin")

    def test_everyday_commands_untouched(self):
        # Even with a dirty tree, these lose nothing and must stay silent.
        repo = self.dirty_repo()
        for cmd in ("git checkout main", "git checkout -b x",
                    "git checkout -b y origin/experimental",
                    "git switch -c z", "git stash", "git stash -u",
                    "git stash push -m wip", "git stash pop",
                    "git rm --cached tracked.txt", "git rm -r --cached .",
                    "git rm other.txt", "git status", "git checkout -",
                    "git branch -d x", "git read-tree HEAD",
                    "git commit -m 'checkout a b'",
                    "git log --grep checkout main other"):
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, repo)),
                              cmd)

    def test_pathspec_from_file_targets_whole_tree(self):
        # Either spelling: the whole tree is checked, and the option's value
        # (here naming the clean other.txt, or a branch) is neither a
        # pathspec nor a tree-ish.
        repo = self.dirty_repo()
        (repo / "list.txt").write_text("other.txt\n")
        for cmd in ("git checkout --pathspec-from-file=list.txt",
                    "git checkout --pathspec-from-file list.txt",
                    "git checkout --pathspec-from-file other.txt",
                    "git checkout --pathspec-from-file main",
                    "git checkout HEAD --pathspec-from-file=list.txt",
                    "git rm -f --pathspec-from-file=list.txt",
                    "git rm -f --pathspec-from-file other.txt",
                    "git restore --pathspec-from-file=list.txt",
                    "git restore --pathspec-from-file other.txt"):
            self.assertDeny(self.script, cmd, "tracked.txt", cwd=repo)
        (repo / "tracked.txt").write_text("a\n")
        for cmd in ("git restore --pathspec-from-file=list.txt",
                    "git restore --pathspec-from-file list.txt",
                    "git restore --staged --pathspec-from-file=list.txt"):
            self.assertAsk(self.script, cmd, cwd=repo)
        clean_repo = self.repo()
        (clean_repo / "list.txt").write_text("tracked.txt\n")
        for cmd in ("git checkout --pathspec-from-file=list.txt",
                    "git checkout --pathspec-from-file list.txt",
                    "git rm -f --pathspec-from-file list.txt"):
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, clean_repo)),
                              cmd)

    def test_checkout_from_treeish_counts_overwritten_ignored(self):
        # An ignored file that exists in the tree-ish is overwritten too;
        # one that doesn't is left alone.
        repo = self.repo()
        (repo / ".gitignore").write_text("gen.txt\n*.log\n")
        git(repo, "add", ".gitignore")
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit",
            "-q", "-m", "ignore")
        git(repo, "checkout", "-q", "-b", "side")
        (repo / "gen.txt").write_text("side\n")
        git(repo, "add", "-f", "gen.txt")
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit",
            "-q", "-m", "side")
        git(repo, "checkout", "-q", "main")
        (repo / "junk.log").write_text("x\n")
        self.assertIsNone(run_guard(self.script, bash_payload(
            "git checkout side .", repo)))
        (repo / "gen.txt").write_text("mine\n")
        self.assertDeny(self.script, "git checkout side -- gen.txt",
                        "gen.txt", cwd=repo)
        self.assertDeny(self.script, "git checkout side .", "gen.txt", cwd=repo)
        self.assertIsNone(run_guard(self.script, bash_payload(
            "git checkout side -- tracked.txt", repo)))

    def test_checkout_single_word_not_a_commit_is_a_path(self):
        repo = self.dirty_repo()
        (repo / "sub").mkdir()
        (repo / "sub" / "a.txt").write_text("a\n")
        git(repo, "add", "sub")
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit",
            "-q", "-m", "sub")
        (repo / "sub" / "a.txt").write_text("changed\n")
        for cmd, needle in (("git checkout tracked.txt", "tracked.txt"),
                            ("git checkout sub", "sub/a.txt"),
                            ("git checkout ./", "tracked.txt"),
                            ("git checkout :/", "tracked.txt"),
                            ("git checkout *.txt", "tracked.txt")):
            self.assertDeny(self.script, cmd, needle, cwd=repo)
        # A clean path, or a word that resolves as a commit, passes.
        for cmd in ("git checkout other.txt", "git checkout main",
                    "git checkout HEAD~0", "git checkout -"):
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, repo)),
                              cmd)
        # A glob is outside the plain grammar: never a silent allow.
        self.assertAsk(self.script, "git checkout *.txt", cwd=self.repo())
        # Repo unknown: can't tell a branch from a path.
        self.assertAsk(self.script, 'cd "$W" && git checkout main', cwd=repo)

    def test_status_runs_without_fsmonitor(self):
        # A repo-configured fsmonitor program never runs from the guard.
        repo = self.repo()
        marker = repo.parent / f"{repo.name}-fsmonitor-ran"
        hook = repo.parent / f"{repo.name}-fsmonitor.sh"
        hook.write_text(f"#!/bin/sh\ntouch {marker}\nexit 1\n")
        hook.chmod(0o755)
        self.addCleanup(lambda: hook.unlink(missing_ok=True))
        self.addCleanup(lambda: marker.unlink(missing_ok=True))
        git(repo, "config", "core.fsmonitor", str(hook))
        git(repo, "status", "--porcelain")
        self.assertTrue(marker.exists(), "fixture: fsmonitor not invoked")
        marker.unlink()
        for cmd in ("git reset --hard", "git checkout tracked.txt",
                    "git checkout main -- tracked.txt", "git rm -f tracked.txt",
                    "git checkout -B other"):
            run_guard(self.script, bash_payload(cmd, repo))
            self.assertFalse(marker.exists(), cmd)

    def test_rm_f_is_not_clean_f(self):
        # The op is read from git's subcommand position, not from a word.
        repo = self.repo()
        (repo / "clean.txt").write_text("c\n")
        git(repo, "add", "clean.txt")
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit",
            "-q", "-m", "clean")
        self.assertIsNone(run_guard(self.script, bash_payload(
            "git rm -f clean.txt", repo)))
        (repo / "scratch.txt").write_text("x\n")
        self.assertIsNone(run_guard(self.script, bash_payload(
            "git rm -f clean.txt", repo)))
        self.assertDeny(self.script, "git clean -f", "scratch.txt", cwd=repo)
        (repo / "clean.txt").write_text("changed\n")
        self.assertDeny(self.script, "git rm -f clean.txt", "clean.txt",
                        cwd=repo)

    def test_branch_force_existing_asks(self):
        repo = self.repo()
        git(repo, "branch", "other")
        for cmd in ("git branch -f other", "git branch -f other main",
                    "git branch --force other HEAD", "git branch -M main other",
                    "git branch -C other", "git branch -m -f main other"):
            self.assertAsk(self.script, cmd, "already exists", cwd=repo)
        self.assertAsk(self.script, "git branch -d -f other", cwd=repo)
        for cmd in ("git branch -f fresh", "git branch -M fresh",
                    "git branch -m other2", "git branch fresh2",
                    "git branch -d other"):
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, repo)),
                              cmd)

    def test_read_tree_update_asks(self):
        repo = self.repo()
        for cmd in ("git read-tree -u --reset HEAD", "git read-tree -m -u HEAD",
                    "git read-tree -mu HEAD"):
            self.assertAsk(self.script, cmd, "read-tree -u", cwd=repo)
        for cmd in ("git read-tree HEAD", "git read-tree -m HEAD"):
            self.assertIsNone(run_guard(self.script, bash_payload(cmd, repo)),
                              cmd)

    def test_stash_then_drop_asks(self):
        # stash -u alone only moves work into a stash; dropping it is what
        # loses it, and that already asks.
        self.assertAsk(self.script, "git stash -u && git stash drop")

    def test_branch_capital_d_trips(self):
        self.assertAsk(self.script, "git branch -D stale-branch")

    def test_branch_lowercase_d_passes(self):
        # The ship skill's routine post-merge cleanup.
        self.assertPass(self.script, "git branch -d merged-branch")

    def test_stash_drop_trips(self):
        self.assertAsk(self.script, "git stash drop stash@{0}")

    def test_restore_dot_trips(self):
        # The modern spelling of `checkout -- .`.
        self.assertAsk(self.script, "git restore .")

    def test_restore_worktree_flag_trips(self):
        self.assertAsk(self.script, "git restore --worktree .")
        self.assertAsk(self.script, "git restore -w some-file.txt")

    def test_restore_staged_dot_asks(self):
        # `--staged .` only unstages. The hook reads the whole command and not each
        # part of it, and one ask too many is the safe direction.
        self.assertAsk(self.script, "git restore --staged .")

    def test_restore_staged_single_file_passes(self):
        # It changes no file, and names one path.
        self.assertPass(self.script, "git restore --staged some-file.txt")

    def test_restore_combined_line_asks(self):
        # A `--staged` earlier in the line does not hide a restore later in it that
        # writes files.
        self.assertAsk(self.script,
                       "git restore --staged file1 && git restore .")
        self.assertAsk(self.script, "git restore . && echo --staged")

    RESTORES = ("git restore tracked.txt", "git restore -- tracked.txt",
                "git restore ./", "git restore :/", "git restore -W tracked.txt",
                "git restore -SW tracked.txt", "git restore -sHEAD tracked.txt",
                "git restore -s HEAD tracked.txt",
                "git restore --source=HEAD tracked.txt",
                "git restore --staged --worktree tracked.txt",
                "git restore --pathspec-from-file=list.txt")

    def test_restore_of_changed_files_is_denied(self):
        # The same as `git checkout -- <file>`.
        repo = self.repo()
        (repo / "tracked.txt").write_text("changed\n")
        for cmd in self.RESTORES:
            with self.subTest(cmd):
                self.assertDeny(self.script, cmd, "tracked.txt", cwd=repo)

    def test_restore_of_files_without_changes_passes(self):
        repo = self.repo()
        for cmd in ("git restore tracked.txt", "git restore -s HEAD tracked.txt"):
            self.assertPass(self.script, cmd, cwd=repo)
        (repo / "other.txt").write_text("b\n")
        git(repo, "add", "other.txt")
        self.assertPass(self.script, "git restore tracked.txt", cwd=repo)

    def test_restore_that_only_unstages_passes(self):
        repo = self.repo()
        (repo / "tracked.txt").write_text("changed\n")
        git(repo, "add", "tracked.txt")
        for cmd in ("git restore --staged tracked.txt", "git restore -S tracked.txt",
                    "git restore --staged -s HEAD tracked.txt"):
            with self.subTest(cmd):
                self.assertPass(self.script, cmd, cwd=repo)

    def test_restore_over_an_untracked_file_is_denied(self):
        repo = self.repo()
        git(repo, "rm", "-q", "--cached", "tracked.txt")
        git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "out")
        self.assertDeny(self.script, "git restore --source HEAD~1 tracked.txt",
                        "tracked.txt", cwd=repo)

    def test_worktree_remove_force_trips(self):
        self.assertAsk(self.script, "git worktree remove --force /tmp/wt-x")

    def test_worktree_remove_plain_passes(self):
        self.assertPass(self.script, "git worktree remove /tmp/wt-x")

    def test_path_containing_guard_words_passes(self):
        # `restore` and `remove` count only before a space or the end of the line, so
        # a part of a path is not read as a verb.
        self.assertPass(self.script,
                        "git add docs/restore-notes/remove-me/restore-root/"
                        "README.md && git commit -m x")

    def test_ask_travels_with_systemMessage(self):
        # An auto permission mode ignores the permissionDecision "ask", and
        # systemMessage always reaches the transcript. So an ask has to have both.
        out = self.assertAsk(self.script, "git push -f origin main")
        self.assertIn("DESTRUCTIVE GIT COMMAND",
                      (out or {}).get("systemMessage", ""))

    # A harness that takes an ask for a yes, such as ZCode: each ask is a deny,
    # except the two routine steps.

    def test_zcode_hardens_must_hold_asks_to_deny(self):
        repo = self.repo()
        git(repo, "branch", "other")
        for cmd in ("git push -f origin main",
                    "git push --mirror origin",
                    "git branch -D stale-branch",
                    "git stash drop stash@{0}",
                    "git restore .",
                    "git read-tree -u --reset HEAD",
                    "git checkout -B other",
                    'cd "$W" && git reset --hard'):
            out = self.assertZcodeDeny(self.script, cmd, cwd=repo)
            self.assertIn(
                "run it by hand",
                out["hookSpecificOutput"]["permissionDecisionReason"], cmd)

    def test_ask_capability_overrides_the_sniffing(self):
        # An adapter exports GUARD_ASK_ENFORCED. It counts more than what the hook
        # finds in the payload, for both values.
        cmd = "git push -f origin main"
        env = {name: entry for name, entry in zcode_env().items() if name != "ZCODE_PROJECT_DIR"}
        for value, want in (("0", "deny"), ("1", "ask")):
            for payload in (bash_payload(cmd), zcode_payload(bash_payload(cmd))):
                rc, raw = run_hook_raw(self.script, payload,
                                       {**env, "GUARD_ASK_ENFORCED": value})
                self.assertEqual(rc, 0)
                got = json.loads(raw)["hookSpecificOutput"]["permissionDecision"]
                self.assertEqual(got, want, f"{value} {payload.keys()}")

    def test_zcode_keeps_the_routine_two_as_ask(self):
        # Skills run these two as cleanup, `ship` after a merge and `use-a-worktree`
        # at the end. Under ZCode they stay an ask, and the reason still reaches the
        # model as context.
        for cmd in ("git push origin --delete some-branch",
                    "git worktree remove --force /tmp/wt-x"):
            rc, raw = run_hook_raw(self.script, zcode_payload(bash_payload(cmd)),
                                   zcode_env())
            self.assertEqual(rc, 0)
            out = json.loads(raw)
            hso = out["hookSpecificOutput"]
            self.assertEqual(hso["permissionDecision"], "ask", cmd)
            self.assertIn("DESTRUCTIVE GIT COMMAND", out["systemMessage"])
            self.assertTrue(model_context(out), cmd)

    def test_zcode_routine_exception_needs_a_single_command(self):
        for cmd in ("git push origin --delete foo && git branch -D bar",
                    "git push origin --delete foo; git reset --hard origin/x",
                    "git push origin --delete experimental",
                    "git push origin :main",
                    "git push origin --delete 'main'",
                    'git push origin --delete "experimental"',
                    "git worktree remove --force /tmp/wt-x && git stash clear"):
            self.assertZcodeDeny(self.script, cmd)

    def test_inherited_zcode_env_does_not_flip_claude_code(self):
        # A Claude Code session started from a ZCode terminal inherits
        # ZCODE_PROJECT_DIR; its snake_case payload keeps asks as asks.
        rc, raw = run_hook_raw(self.script,
                               bash_payload("git branch -D stale-branch"),
                               zcode_env())
        self.assertEqual(json.loads(raw)["hookSpecificOutput"]
                         ["permissionDecision"], "ask")

    def test_zcode_tier1_deny_unchanged(self):
        # What the state of the tree decides stays a deny.
        repo = self.repo()
        (repo / "tracked.txt").write_text("changed\n")
        rc, raw = run_hook_raw(self.script,
                               zcode_payload(bash_payload("git reset --hard", repo)),
                               zcode_env())
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(raw)["hookSpecificOutput"]
                         ["permissionDecision"], "deny")

    def test_benign_commands_pass(self):
        for cmd in ("git status -sb", "git add -A", "git log --oneline -5",
                    "just build"):
            self.assertPass(self.script, cmd)



class TakingOneSide(GuardCase):
    """`checkout --ours` and `--theirs` on a path in conflict. Both sides are in the
    commits, and `checkout -m` makes the conflict again."""
    script = HOOKS / "git-guard-pretooluse.sh"

    def conflict(self, command):
        """A repository in which this command stopped at a conflict in
        tracked.txt, with own.txt changed beside it."""
        repo = make_repo("git-guard-side-")
        self.addCleanup(shutil.rmtree, repo, ignore_errors=True)
        git(repo, "config", "user.email", "t@t")
        git(repo, "config", "user.name", "t")
        (repo / "own.txt").write_text("a\n")
        (repo / "folder").mkdir()
        (repo / "folder/tracked.txt").write_text("a\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "own")
        git(repo, "branch", "other")
        for branch in ("other", "main"):
            git(repo, "switch", "-q", branch)
            for name in ("tracked.txt", "folder/tracked.txt"):
                (repo / name).write_text(f"{branch}\n")
            git(repo, "commit", "-qam", branch)
        stopped = subprocess.run(["git", "-C", str(repo), *command],
                                 capture_output=True, text=True)
        self.assertNotEqual(stopped.returncode, 0, stopped.stdout)
        self.assertIn("UU tracked.txt", git(repo, "status", "--porcelain"))
        return repo

    def test_a_path_in_conflict_passes(self):
        for command in (["rebase", "other"], ["merge", "other"],
                        ["cherry-pick", "other"]):
            repo = self.conflict(command)
            for side in ("--ours", "--theirs"):
                for paths in ("tracked.txt", "-- tracked.txt",
                              "tracked.txt folder/tracked.txt", "-- folder"):
                    with self.subTest(command=command[0], side=side, paths=paths):
                        self.assertPass(self.script, f"git checkout {side} {paths}",
                                        cwd=repo)
                        self.assertPass(
                            self.script,
                            f"git -C {repo} checkout {side} {paths} && git status")

    def test_a_path_that_is_only_changed_is_denied(self):
        repo = self.conflict(["merge", "other"])
        (repo / "own.txt").write_text("mine\n")
        for paths in ("own.txt", "tracked.txt own.txt", "-- own.txt tracked.txt"):
            out = self.assertDeny(self.script, f"git checkout --ours {paths}",
                                  "own.txt", cwd=repo)
            # Only what would be lost is named.
            self.assertNotIn("UU", out["hookSpecificOutput"][
                "permissionDecisionReason"])

    def test_a_folder_counts_what_is_changed_in_it(self):
        repo = self.conflict(["merge", "other"])
        for command in ("git checkout --ours .", "git checkout --theirs -- ."):
            self.assertPass(self.script, command, cwd=repo)
        (repo / "own.txt").write_text("mine\n")
        for command in ("git checkout --ours .", "git checkout --theirs -- ."):
            self.assertDeny(self.script, command, "own.txt", cwd=repo)

    def test_paths_that_the_command_does_not_name(self):
        repo = self.conflict(["merge", "other"])
        for command in ("git checkout --ours --pathspec-from-file=list",
                        "git checkout -f --ours tracked.txt"):
            self.assertDeny(self.script, command, "tracked.txt", cwd=repo)

    def test_another_command_on_a_path_in_conflict_is_denied(self):
        repo = self.conflict(["merge", "other"])
        for command in ("git checkout -- tracked.txt", "git checkout HEAD tracked.txt",
                        "git checkout --conflict=merge tracked.txt",
                        "git rm -f tracked.txt", "git reset --hard"):
            self.assertDeny(self.script, command, "tracked.txt", cwd=repo)

    def test_with_nothing_in_progress_it_is_denied(self):
        # A stash that does not apply leaves a conflict, and no commit has its sides.
        repo = make_repo("git-guard-stash-")
        self.addCleanup(shutil.rmtree, repo, ignore_errors=True)
        git(repo, "config", "user.email", "t@t")
        git(repo, "config", "user.name", "t")
        (repo / "tracked.txt").write_text("stashed\n")
        git(repo, "stash", "-q")
        (repo / "tracked.txt").write_text("committed\n")
        git(repo, "commit", "-qam", "x")
        subprocess.run(["git", "-C", str(repo), "stash", "pop", "-q"],
                       capture_output=True)
        self.assertIn("UU tracked.txt", git(repo, "status", "--porcelain"))
        self.assertDeny(self.script, "git checkout --theirs tracked.txt",
                        "tracked.txt", cwd=repo)


class Launcher(unittest.TestCase):
    """git-guard-pretooluse.sh, which only starts git_guard.py."""

    def test_without_python_it_says_that_it_did_not_check(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ("bash", "cat"):
                os.symlink(shutil.which(name), pathlib.Path(directory) / name)
            returncode, out = run_hook_raw(
                HOOKS / "git-guard-pretooluse.sh", bash_payload("git reset --hard"),
                {**os.environ, "PATH": directory})
        self.assertEqual(returncode, 0)
        self.assertIn("python3 is missing", json.loads(out)["systemMessage"])

    def test_an_old_python_can_read_it(self):
        # macOS has 3.9, and a syntax error would let each command run.
        for name in ("git_guard.py", "shell_vars.py", "heredoc_data.py"):
            with self.subTest(name):
                ast.parse((HOOKS / name).read_text(), feature_version=(3, 9))

    def test_input_of_another_shape_is_no_command(self):
        for payload in ({}, [], {"tool_input": None}, {"tool_input": {"command": 3}},
                        {"tool_input": ["git reset --hard"]}):
            with self.subTest(payload):
                self.assertEqual(run_hook_raw(HOOKS / "git-guard-pretooluse.sh", payload),
                                 (0, ""))


class ReadsLikeBash(unittest.TestCase):
    """The words that git_guard.py finds are the ones that bash passes on."""

    LINES = (
        "p a 'b c' \"d e\" \\f g\\ h 'i\\j' \"k\\\"l\"", "p a'b'\"c\"d '' \"\"", "p a#b # c; p d",
        "p \\\n a \"b\\\nc\"", "p ~ ~/x \"~\" a~b --x=~", "p s@{1} {a} a{b}c \"{a,b}\" '*' \\$x '$x'",
        "p a;p b && p c\np d", "p a >/dev/null 2>&1 b", "p a 3>&1 {fd}</dev/null b", "p a &>/dev/null b",
        "p a <<<\"b c\" d", "p a <<EOF b\nx; p y '\nEOF\np c", "p a <<-'E F'\n\tx\n\tE F\np b",
        "p a <<A <<B\n1\nA\n2\nB\np b", "if true; then p a; fi", "( p a ); { p b; }",
        "! p a", "while p a; true; do p b; break; done", "p \\\\ \"\\\\\" '\\'", "p [ ] = % ^ + , : @", "p \u00fc",
        "p \"$(cat <<'EOF'\nit's \\\"b\\\" $x )\n\nEOF\n)\" c", "p \"a$(cat <<-\"E\"\n\t\tb\n\tE\n\t)c\"")

    def test_the_words(self):
        module = types.ModuleType("git_guard")
        exec(compile((HOOKS / "git_guard.py").read_text(), "git_guard.py", "exec"),
             module.__dict__)
        start = 'cd /; p() { printf "<" >&9; printf "%s|" "$@" >&9; printf ">" >&9; }\n'
        for line in self.LINES:
            with self.subTest(line):
                words = [[word.text for word in command.words[1:]]
                         for command in module.read_commands(line)
                         if command.words[:1] and command.words[0].text == "p"]
                with tempfile.TemporaryFile() as passed:
                    subprocess.run(["bash", "-c", f"exec 9>&{passed.fileno()}\n{start}{line}"],
                                   pass_fds=[passed.fileno()], check=False,
                                   stdin=subprocess.DEVNULL, capture_output=True)
                    passed.seek(0)
                    real = passed.read().decode()
                self.assertTrue(real)
                self.assertEqual("".join(
                    "<" + "".join(f"{word}|" for word in group or [""]) + ">"
                    for group in words), real)

    def test_a_word_that_only_the_shell_knows_is_not_certain(self):
        module = types.ModuleType("git_guard")
        exec(compile((HOOKS / "git_guard.py").read_text(), "git_guard.py", "exec"),
             module.__dict__)
        for word in ("$x", '"$x"', "${x}", "a$1", "$(p)", '"$(p)"', "`p`", "*", "a?", "[ab]",
                     "{a,b}", "{1..3}", "~root", "<(p)", "$((1+1))", "$@", "a\"$x\"b", "$'a'"):
            with self.subTest(word):
                command, = module.read_commands(f"p {word}")
                self.assertFalse(command.words[1].sure)


class InheritsFromReader(unittest.TestCase):
    """A repository's own guards can inherit from `Reader`, and have attributes of their own."""

    def test_a_subclass_can_count_its_groups(self):
        git_guard = types.ModuleType("git_guard")
        exec(compile((HOOKS / "git_guard.py").read_text(), "git_guard.py", "exec"),
             git_guard.__dict__)

        # From a hook of a repository that uses helen.
        class CountingReader(git_guard.Reader):
            def __init__(self, text):
                super().__init__(text)
                self.groups, self.opened = (), 0

            def finish(self, operator):
                super().finish(operator)
                if operator == "(":
                    self.opened += 1
                    self.groups += (self.opened,)
                elif operator == ")":
                    self.groups = self.groups[:-1]

        text = "one; (two; { three; }) | four"
        reader = CountingReader(text)
        read = [(command.raw, command.in_piped_group) for command in reader.read()]
        self.assertEqual(read, [(command.raw, command.in_piped_group)
                                for command in git_guard.Reader(text).read()])
        self.assertEqual([raw for raw, piped in read if piped], ["two", "three"])
        self.assertEqual((reader.groups, reader.opened), ((), 1))


class ShellVars(unittest.TestCase):
    """shell_vars.py, which git-guard uses to follow a path the command
    assigns at its start. Wrong output there makes the guard check the
    wrong repo, so every uncertain shape must come back unchanged."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(HOOKS))
        try:
            import shell_vars
        finally:
            sys.path.remove(str(HOOKS))
        cls.mod = shell_vars

    def test_resolves_a_leading_assignment(self):
        self.assertEqual(
            self.mod.resolve('set -e\nrepo=/a/b\ngit -C "$repo" status'),
            "set -e\ngit -C /a/b status")
        self.assertEqual(
            self.mod.resolve("top=/a; repo=$top/b && git -C ${repo} status"),
            "git -C /a/b status")

    def test_a_reference_inside_a_longer_double_quoted_word_keeps_quotes(self):
        self.assertEqual(self.mod.resolve('repo=/a; echo "in $repo now"'),
                         'echo "in /a now"')

    def test_leading_tilde_expands(self):
        home = os.path.expanduser("~")
        self.assertEqual(self.mod.resolve("repo=~/x; git -C $repo status"),
                         f"git -C {home}/x status")

    def test_uncertain_shapes_come_back_unchanged(self):
        for command in (
                "git status",
                "cd /x; repo=/a; git -C $repo status",
                "REPO=/a; git -C $REPO status",
                "repo=/a git -C $repo status",
                "repo=$(pwd); git -C $repo status",
                "repo='/a'; git -C $repo status",
                "repo=/a/*; git -C $repo status",
                "repo=$other/a; git -C $repo status",
                "repo=/a~b; git -C $repo status",
                "repo=/a; repo=/b; x=1; repo=/c; read repo; git -C $repo status",
                "repo=/a; unset repo; git -C $repo status",
                "repo=/a; export repo=/b; git -C $repo status",
                "repo=/a; for repo in /b; do git -C $repo status; done",
                "repo=/a; echo ${repo:=/b}; git -C $repo status",
                "repo=/a; eval 'repo=/b'; git -C $repo status",
                "repo=/a; bash <<'EOF'\ngit -C $repo status\nEOF",
                "repo=/a; echo `pwd`; git -C $repo status",
                "repo=/a; printf -v repo %s /b; git -C $repo status",
                "repo=/a; mapfile -t repo < f; git -C $repo status",
                "repo=/a; readarray repo < f; git -C $repo status",
                "repo=/a; getopts ab repo; git -C $repo status",
                "repo=/a; (( repo = 1 )); git -C $repo status",
                "repo=/a; let 'repo = 1'; git -C $repo status",
                "repo=/a; wait -p repo; git -C $repo status",
                "repo=/a; coproc repo { true; }; git -C $repo status",
                "repo=/a; . ./f.sh; git -C $repo status",
                "repo=/a; if true; then . ./f.sh; fi; git -C $repo status",
                "repo=/a || git -C $repo status"):
            self.assertEqual(self.mod.resolve(command), command, command)

    def test_a_name_that_changes_later_is_not_resolved(self):
        for change in ("tree+=/x", "tree[0]=/x", "tree[1+1]+=x", "select tree in a; do :; done",
                       "read -r tree", "for tree in a; do :; done"):
            command = f"tree=/abs/path; {change}; git -C $tree reset --hard"
            with self.subTest(change):
                self.assertEqual(self.mod.resolve(command), command)
        # Another name that ends or starts in the same way is not it.
        for other in ("subtree+=x", "trees[0]=x"):
            with self.subTest(other):
                self.assertIn("git -C /abs/path", self.mod.resolve(
                    f"tree=/abs/path; {other}; git -C $tree status"))

    def test_single_quotes_and_escapes_are_not_substituted(self):
        self.assertEqual(
            self.mod.resolve("repo=/a; bash -c 'git -C $repo status'; echo \\$repo"),
            "bash -c 'git -C $repo status'; echo \\$repo")

    def test_reads_stdin_and_writes_stdout(self):
        result = subprocess.run([sys.executable, str(HOOKS / "shell_vars.py")],
                                input="repo=/a; git -C $repo status",
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "git -C /a status")


class HeredocData(unittest.TestCase):
    """heredoc_data.py, which git-guard uses to skip commit-message
    heredoc bodies. Anything it is unsure of must come back unchanged."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(HOOKS))
        try:
            import heredoc_data
        finally:
            sys.path.remove(str(HOOKS))
        cls.mod = heredoc_data

    def test_strips_a_message_body_and_its_terminator(self):
        self.assertEqual(
            self.mod.strip("just agent commit -- a b <<'EOF'\nline one\n"
                           "line two\nEOF\ngit status"),
            "just agent commit -- a b <<'EOF'\ngit status")
        self.assertEqual(
            self.mod.strip('git commit -F - <<-"END"\n\tbody\n\tEND'),
            'git commit -F - <<-"END"')

    def test_a_trailing_exit_on_failure_is_allowed(self):
        # `|| exit N` after the delimiter only stops the call when the
        # commit fails; the body still feeds the commit alone.
        for opener in ("just agent commit -- a <<'EOF' || exit 1",
                       "git commit -F - <<'EOF' || exit",
                       "just agent commit -- a <<'EOF'  ||  exit 7"):
            self.assertEqual(self.mod.strip(opener + "\nbody\nEOF"), opener,
                             opener)

    def test_other_heredocs_come_back_unchanged(self):
        for command in (
                "bash <<'EOF'\nbody\nEOF",
                "python3 - <<'EOF'\nbody\nEOF",
                "cat > file <<'EOF'\nbody\nEOF",
                "git commit -m x <<'EOF'\nbody\nEOF",
                "just agent commit -- x <<'EOF' | bash\nbody\nEOF",
                "just agent commit -- $(pwd) <<'EOF'\nbody\nEOF",
                "true; just agent commit -- x <<'EOF'\nbody\nEOF",
                "just agent commit <<'EOF' <<'TWO'\nbody\nEOF\nTWO",
                "just agent commit -- x <<'EOF'\nno terminator",
                "just agent commit -- x <<'EOF'\n\tbody\n\tEOF",
                "just agent commit -- x <<EOF\nbody\nEOF",
                "git commit -F - <<-END\n\tbody\n\tEND",
                "just agent commit -- x <<'EOF' || bash\nbody\nEOF",
                # The line before goes on in this one, so another command reads it.
                "bash -s \\\ngit commit -F - <<'EOF'\nbody\nEOF",
                "just agent commit -- x <<'EOF' || exit 1; bash\nbody\nEOF"):
            self.assertEqual(self.mod.strip(command), command, command)

    def test_reads_stdin_and_writes_stdout(self):
        result = subprocess.run(
            [sys.executable, str(HOOKS / "heredoc_data.py")],
            input="just agent commit -- x <<'EOF'\nbody\nEOF",
            capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout, "just agent commit -- x <<'EOF'")


class Settings(GuardCase):
    def test_a_trunk_is_never_a_routine_step(self):
        for branch in ("main", "experimental"):
            self.assertZcodeDeny(HOOKS / "git-guard-pretooluse.sh",
                                 f"git push origin --delete {branch}")


if __name__ == "__main__":
    unittest.main()
