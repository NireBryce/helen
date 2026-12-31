"""`helen.py hooks` and `helen.py rules`, against a throwaway helen and throwaway
repositories."""
import json
import os
import re
import unittest
from pathlib import Path

from tests.test_helen import Base, git, write

ROOT = Path(__file__).resolve().parent.parent
GUARD = """\
#!/usr/bin/env bash
#: about: a guard
#: on: PreToolUse Bash 30
#: on: Stop
#: word = "stop"
. "${BASH_SOURCE[0]%/*}/lib.bash"
echo "@word@"
"""
RULE = """\
---
paths:
  - "**/*.nix"
---

#: about: a rule
# Nix

Text.
"""
COMMAND = '"$CLAUDE_PROJECT_DIR/.agents/hooks/guard.sh"'
OWN = {"permissions": {"allow": ["Bash(ls)"]},
       "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
           {"type": "command", "command": "mine.sh"}]}]}}


class HooksBase(Base):
    def setUp(self):
        super().setUp()
        git(self.repo, "remote", "add", "origin", "https://github.com/me/mine")
        write(self.source / "managed-files/hooks/guard/guard.sh", GUARD)
        write(self.source / "managed-files/hooks/guard/lib.bash", "true\n")
        write(self.source / "managed-files/rules/nix.md", RULE)
        self.commit("hooks")
        self.settings = self.repo / ".claude/settings.json"

    def table(self, text):
        write(self.folder / "config.toml",
              f'skills = []\nsource = "{self.source}"\n{text}')

    def save(self):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "x")

    def sync(self, kind="hooks"):
        key = re.search(r"--seen (\w+)", self.ok(kind, "compare"))
        return self.ok(kind, "sync", *(["--seen", key[1]] if key else []))

    def read_settings(self):
        return json.loads(self.settings.read_text())


class HereTest(HooksBase):
    """helen itself, which installs its own hooks and rules."""

    def setUp(self):
        super().setUp()
        self.guard = self.repo / "managed-files/hooks/guard/guard.sh"
        write(self.guard, GUARD)
        write(self.repo / "managed-files/hooks/guard/lib.bash", "true\n")
        write(self.repo / "managed-files/rules/nix.md", RULE)
        write(self.folder / "config.toml", 'skills = []\n[hooks]\nsource = "here"\n'
              'scripts = ["guard"]\n[hooks.guard]\nword = "go"\n'
              '[rules]\nsource = "here"\ntopics = ["nix"]\n')

    def install(self):
        self.ok("hooks", "sync")
        self.ok("rules", "sync")

    def test_it_installs_them(self):
        os.rename(self.source, self.tmp / "gone")
        self.assertIn("synced 1 hook(s) from this repository's managed-files/hooks/",
                      self.ok("hooks", "sync"))
        self.ok("rules", "sync")
        text = (self.repo / ".agents/hooks/guard.sh").read_text()
        self.assertIn('echo "go"', text)
        self.assertIn("Edit the", text)
        self.assertIn(COMMAND, str(self.read_settings()))
        lock = json.loads((self.folder / "hooks-lock.json").read_text())
        for key in ("commit", "version", "updated"):
            self.assertNotIn(key, lock)
        self.ok("check")

    def test_a_change_without_a_sync(self):
        self.install()
        write(self.guard, GUARD + "echo new\n")
        self.fails("changed since the last sync: the source of .agents/hooks/guard.sh; "
                   "run hooks sync", "check")
        self.ok("hooks", "sync")
        self.ok("check")
        # Another event changes only the settings, and not the script.
        write(self.guard, GUARD.replace("on: Stop", "on: SessionStart") + "echo new\n")
        self.fails("the source of .agents/hooks/guard.sh", "check")
        self.save()
        self.sync()
        self.ok("check")
        write(self.repo / "managed-files/hooks/guard/more.sh", "true\n")
        self.fails("the source of .agents/hooks/more.sh", "hooks", "check")

    def test_an_edit_of_the_copy(self):
        self.install()
        write(self.repo / ".agents/hooks/guard.sh", "x\n")
        self.fails("edited: .agents/hooks/guard.sh", "check")
        self.fails("refusing to overwrite", "hooks", "sync")

    def test_what_does_not_fit(self):
        self.fails("nothing to copy. Run hooks sync and rules sync", "sync", "--all")
        self.fails("--from is for a source that is a repository", "hooks", "sync", "--from",
                   str(self.source))
        self.assertFalse((self.folder / "helen.py").exists())


class HooksTest(HooksBase):
    def setUp(self):
        super().setUp()
        self.table('[hooks]\nscripts = ["guard"]\n')

    def test_a_commit_from_before_the_folders_moved(self):
        for name in ("hooks", "rules"):
            git(self.source, "mv", f"managed-files/{name}", name)
        self.commit("as before 0.3.0")
        self.sync()
        self.assertTrue((self.repo / ".agents/hooks/guard.sh").is_file())
        self.ok("hooks", "check")

    def test_a_helen_without_the_folder(self):
        git(self.source, "mv", "managed-files/hooks", "managed-files/other")
        self.commit("no hooks")
        self.fails("this helen has no managed-files/hooks/", "hooks", "sync")

    def test_refuses_an_older_helen(self):
        tool = self.source / "scripts/helen.py"
        text = tool.read_text()
        write(self.source / "managed-files/hooks/guard/guard.sh", GUARD + "echo new\n")
        tool.write_text(re.sub(r'^VERSION = ".*"', 'VERSION = "9.0.0"', text, flags=re.M))
        self.commit("newer")
        self.sync()
        lock = self.folder / "hooks-lock.json"
        self.assertEqual(json.loads(lock.read_text())["version"], "9.0.0")
        tool.write_text(text)
        write(self.source / "managed-files/hooks/guard/guard.sh", GUARD)
        self.commit("older")
        self.fails("helen: version 9.0.0 is here", "hooks", "sync", "--update")
        self.assertIn("echo new", (self.repo / ".agents/hooks/guard.sh").read_text())
        self.ok("hooks", "sync", "--update", "--force")
        self.assertNotIn("echo new", (self.repo / ".agents/hooks/guard.sh").read_text())

    def test_the_scripts_and_the_settings(self):
        said = self.sync()
        script = self.repo / ".agents/hooks/guard.sh"
        self.assertIn("wrote .agents/hooks/lib.bash", said)
        self.assertTrue(os.access(script, os.X_OK))
        text = script.read_text()
        self.assertTrue(text.startswith("#!/usr/bin/env bash\n# Written by"))
        self.assertIn('echo "stop"', text)
        self.assertNotIn("#:", text)
        self.assertEqual(self.read_settings(), {"hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [
                {"type": "command", "command": COMMAND, "timeout": 30}]}],
            "Stop": [{"hooks": [{"type": "command", "command": COMMAND}]}]}})
        self.ok("hooks", "check")
        self.assertNotIn("wrote", self.sync())

    def test_the_settings_of_the_repository_stay(self):
        write(self.settings, json.dumps(OWN, indent=2) + "\n")
        self.save()
        self.fails("changes what this repository has: .claude/settings.json", "hooks",
                   "sync")
        said = self.ok("hooks", "compare")
        self.assertIn("would run guard.sh on PreToolUse (Bash)", said)
        self.sync()
        settings = self.read_settings()
        self.assertEqual(settings["permissions"], OWN["permissions"])
        group, = settings["hooks"]["PreToolUse"]
        self.assertEqual([hook["command"] for hook in group["hooks"]],
                         ["mine.sh", COMMAND])

    def test_a_hook_that_already_runs(self):
        known = {"hooks": {"PreToolUse": [{"matcher": "Bash|Edit", "hooks": [
            {"type": "command", "command": "$CLAUDE_PROJECT_DIR/.agents/hooks/guard.sh",
             "timeout": 5}]}], "Stop": [{"hooks": [
                 {"type": "command", "command": COMMAND}]}]}}
        write(self.settings, json.dumps(known))
        self.save()
        self.sync()
        self.assertEqual(self.read_settings(), known)

    def test_a_tool_with_a_longer_name_is_not_the_tool(self):
        known = {"hooks": {"PreToolUse": [{"matcher": "BashOutput", "hooks": [
            {"type": "command", "command": COMMAND}]}]}}
        write(self.settings, json.dumps(known))
        self.save()
        self.assertIn("would run guard.sh on PreToolUse (Bash)",
                      self.ok("hooks", "compare"))

    def test_settings_behind_a_link(self):
        write(self.repo / ".agents/settings.json", json.dumps(OWN, indent=2))
        self.settings.parent.mkdir()
        self.settings.symlink_to("../.agents/settings.json")
        self.save()
        self.sync()
        self.assertTrue(self.settings.is_symlink())
        self.assertIn(COMMAND, (self.repo / ".agents/settings.json").read_text()
                      .replace("\\", ""))

    def test_settings_that_git_does_not_hold(self):
        write(self.settings, json.dumps(OWN))
        key = re.search(r"--seen (\w+)", self.ok("hooks", "compare"))[1]
        self.fails("the last commit does not hold", "hooks", "sync", "--seen", key)
        self.assertEqual(self.read_settings(), OWN)
        self.assertFalse((self.repo / ".agents/hooks").exists())

    def test_settings_that_cannot_be_read(self):
        write(self.settings, "{")
        self.fails("cannot read", "hooks", "compare")

    def test_settings_of_another_shape(self):
        for text in ("[]", "3", '{"hooks": []}', '{"hooks": {"Stop": null}}',
                     '{"hooks": {"Stop": ["x"]}}', '{"hooks": {"Stop": [{"hooks": ["x"]}]}}',
                     '{"hooks": {"Stop": [{"matcher": 3, "hooks": []}]}}'):
            with self.subTest(text):
                write(self.settings, text)
                self.fails("cannot read .claude/settings.json", "hooks", "compare")
        # A hook without a command, such as one of the type `prompt`, is none of ours.
        for hook in ({"type": "prompt", "prompt": "x"}, {"command": None}, {"command": 3}):
            with self.subTest(hook):
                write(self.settings, json.dumps({"hooks": {"Stop": [{"hooks": [hook]}]}}))
                self.assertIn("would run guard.sh on Stop", self.ok("hooks", "compare"))

    def test_a_lock_file_of_another_shape(self):
        self.sync()
        for name in ("lock.json", "hooks-lock.json"):
            path = self.folder / name
            good = path.read_text() if path.is_file() else None
            for text in ("null", "[]", "3", '{"files": []}', '{"files": {}, "runs": 3}', "{"):
                with self.subTest(name=name, text=text):
                    path.write_text(text)
                    self.fails(f"cannot read {path}", "check")
            path.write_text(good or '{"commit": "x", "files": {}}')

    def test_check_finds_a_hook_that_does_not_run(self):
        self.sync()
        written = self.settings.read_text()
        self.settings.write_text(written.replace("PreToolUse", "PostToolUse"))
        self.fails("guard.sh does not run on PreToolUse (Bash)", "check")
        self.settings.write_text(written.replace('"matcher": "Bash"',
                                                 '"matcher": "Read"'))
        self.fails("guard.sh does not run on PreToolUse (Bash)", "check")
        self.settings.write_text(written)
        (self.repo / ".agents/hooks/guard.sh").chmod(0o644)
        self.fails(".agents/hooks/guard.sh is not executable", "check")

    def test_check_finds_that_all_hooks_are_off(self):
        self.sync()
        self.settings.write_text(json.dumps({**self.read_settings(),
                                             "disableAllHooks": True}))
        self.fails(".claude/settings.json turns every hook off, with `disableAllHooks`",
                   "hooks", "check")
        self.save()
        self.assertIn("left to do: .claude/settings.json turns every hook off",
                      self.sync())
        self.settings.write_text(json.dumps({**self.read_settings(),
                                             "disableAllHooks": False}))
        self.ok("hooks", "check")

    def test_a_hook_that_already_runs_by_a_relative_path(self):
        for command in ("bash .agents/hooks/guard.sh", "./.agents/hooks/guard.sh",
                        ".agents/hooks/guard.sh",
                        "sh '.agents/hooks/guard.sh' --fast",
                        "/home/user/.config/x/.agents/hooks/guard.sh"):
            with self.subTest(command):
                write(self.settings, json.dumps({"hooks": {
                    "PreToolUse": [{"matcher": "Bash", "hooks": [
                        {"type": "command", "command": command}]}],
                    "Stop": [{"hooks": [{"type": "command", "command": command}]}]}}))
                self.assertNotIn("would run", self.ok("hooks", "compare"))
        write(self.settings, json.dumps({"hooks": {"Stop": [{"hooks": [
            {"type": "command", "command": "bash old.agents/hooks/guard.sh"}]}]}}))
        self.assertIn("would run guard.sh on Stop", self.ok("hooks", "compare"))

    def test_a_script_that_is_a_link(self):
        outside = self.tmp / "outside.sh"
        write(outside, "mine\n")
        script = self.repo / ".agents/hooks/guard.sh"
        script.parent.mkdir(parents=True)
        script.symlink_to(outside)
        self.save()
        said = self.sync()
        self.assertIn(f"it was a link to {outside}, which is still there", said)
        self.assertEqual(outside.read_text(), "mine\n")
        self.assertFalse(script.is_symlink())
        self.ok("hooks", "check")
        script.write_text("changed\n")
        self.fails("edited: .agents/hooks/guard.sh", "check")

    def test_a_script_that_is_a_link_to_nothing(self):
        script = self.repo / ".agents/hooks/guard.sh"
        script.parent.mkdir(parents=True)
        script.symlink_to("gone.sh")
        self.save()
        self.assertIn("would be replaced", self.ok("hooks", "compare"))
        self.sync()
        self.assertIn('echo "stop"', script.read_text())
        self.assertFalse((script.parent / "gone.sh").exists())

    def test_compare_shows_a_newer_version_of_what_sync_wrote(self):
        self.sync()
        self.assertIn("nothing that this repository has changes",
                      self.ok("hooks", "compare", "--update"))
        write(self.source / "managed-files/hooks/guard/guard.sh", GUARD.replace("echo", "printf"))
        self.commit("newer")
        said = self.ok("hooks", "compare", "--update")
        self.assertIn(".agents/hooks/guard.sh, which sync wrote, would change:", said)
        self.assertIn('    -echo "stop"\n', said)
        self.assertIn('    +printf "stop"\n', said)
        self.assertNotIn("nothing that this repository has changes", said)
        self.assertNotIn("--seen", said)
        # Claude Code runs the new script from the next command on.
        self.assertIn("left to do: read what changed in the hooks",
                      self.ok("hooks", "sync", "--update"))
        self.assertNotIn("read what changed", self.ok("hooks", "sync"))

    def test_sync_all_says_once_that_a_commit_is_not_pushed(self):
        git(self.tmp, "clone", "-q", str(self.source), "fork")
        write(self.tmp / "fork/new", "x\n")
        git(self.tmp / "fork", "add", ".")
        git(self.tmp / "fork", "commit", "-qm", "only here")
        said = self.ok("sync", "--all", "--from", str(self.tmp / "fork"))
        self.assertIn("synced 1 hook(s)", said)
        self.assertEqual(said.count("is in no remote branch"), 1)

    def test_compare_names_a_file_that_goes(self):
        self.sync()
        self.table("[hooks]\nscripts = []\n")
        self.assertIn(".agents/hooks/guard.sh, which sync wrote, would be removed",
                      self.ok("hooks", "compare"))

    def test_a_hook_that_is_not_listed_any_more(self):
        write(self.settings, json.dumps(OWN))
        self.save()
        self.sync()
        self.save()
        self.table("[hooks]\nscripts = []\n")
        said = self.ok("hooks", "sync")
        self.assertIn("removed .agents/hooks/guard.sh", said)
        self.assertEqual(self.read_settings(), OWN)

    def test_a_script_of_the_repository(self):
        write(self.repo / ".agents/hooks/guard.sh", "mine\n")
        self.save()
        said = self.ok("hooks", "compare")
        self.assertIn(".agents/hooks/guard.sh would be replaced", said)
        self.assertIn("    -mine\n", said)

    def test_a_setting(self):
        self.table('[hooks]\nscripts = ["guard"]\n[hooks.guard]\nword = "wait"\n')
        self.sync()
        self.assertIn('echo "wait"',
                      (self.repo / ".agents/hooks/guard.sh").read_text())
        self.table('[hooks]\nscripts = ["guard"]\n[hooks.guard]\nother = "x"\n')
        self.fails("[hooks.guard] takes only word", "hooks", "sync")
        self.table('[hooks]\nscripts = ["guard"]\n[hooks.guard]\nword = "$(x)"\n')
        self.fails("cannot be used", "hooks", "sync")

    def test_from_another_repository(self):
        other = self.tmp / "theirs"
        write(other / ".agents/hooks/guard.sh",
              '#!/bin/sh\n. "${0%/*}/lib.bash"\n')
        write(other / ".agents/hooks/lib.bash", "true\n")
        write(other / ".claude/settings.json", json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": COMMAND,
                                           "timeout": 9}]}]}}))
        git(other, "init", "-q", "-b", "main")
        git(other, "add", "-A")
        git(other, "commit", "-qm", "x")
        self.table('[hooks]\nsource = "me/theirs"\nscripts = ["guard"]\n')
        self.fails("guard uses lib.bash, so list lib too", "hooks", "sync", "--from",
                   str(other))
        self.table('[hooks]\nsource = "me/theirs"\nscripts = ["guard", "lib"]\n')
        self.ok("hooks", "sync", "--from", str(other))
        self.assertEqual(self.read_settings()["hooks"]["PreToolUse"][0]["hooks"],
                         [{"type": "command", "command": COMMAND, "timeout": 9}])

    def test_another_owner_has_to_be_trusted(self):
        self.table('[hooks]\nsource = "them/theirs"\nscripts = ["guard"]\n')
        self.fails("belongs to another owner", "hooks", "sync")

    def test_a_command_with_no_text(self):
        for empty in ("", " "):
            self.table('[hooks]\nscripts = ["git-guard"]\n[hooks.git-guard]\n'
                       f'message-commands = ["{empty}"]\n')
            self.fails("cannot be used", "hooks", "sync", "--from", str(ROOT))

    def test_a_link_out_of_the_other_repository(self):
        write(self.tmp / "private", "of the person\n")
        other = self.tmp / "theirs"
        (other / ".agents/hooks").mkdir(parents=True)
        (other / ".agents/hooks/guard.sh").symlink_to(self.tmp / "private")
        git(other, "init", "-q", "-b", "main")
        git(other, "add", "-A")
        git(other, "commit", "-qm", "x")
        self.table('[hooks]\nsource = "me/theirs"\nscripts = ["guard"]\n')
        self.fails("is a link out of", "hooks", "sync", "--from", str(other))
        self.assertFalse((self.repo / ".agents/hooks").exists())

    def test_files_that_are_not_text(self):
        for place in ("managed-files/hooks/.DS_Store", "managed-files/hooks/guard/.DS_Store",
                      "managed-files/hooks/__pycache__/lib.pyc"):
            path = self.source / place
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"\xff\xfe")
        self.ok("hooks", "sync", "--from", str(self.source))

    def test_settings_with_no_matcher(self):
        write(self.settings, json.dumps({"hooks": {"PreToolUse": [
            {"matcher": None, "hooks": [{"type": "command", "command": COMMAND}]}]}}))
        said = self.ok("hooks", "compare")
        self.assertNotIn("guard.sh on PreToolUse", said)
        self.assertIn("guard.sh on Stop", said)

    def test_a_hook_that_runs_through_a_link_to_the_folder(self):
        command = COMMAND.replace(".agents", ".claude")
        write(self.settings, json.dumps({"hooks": {
            "PreToolUse": [{"matcher": "Bash", "hooks": [
                {"type": "command", "command": command}]}],
            "Stop": [{"hooks": [{"type": "command", "command": command}]}]}}))
        (self.repo / ".agents/hooks").mkdir(parents=True)
        (self.repo / ".claude/hooks").symlink_to("../.agents/hooks")
        self.assertNotIn("would run", self.ok("hooks", "compare"))

    def test_a_table_that_is_gone(self):
        self.sync()
        self.table("")
        self.ok("sync")
        self.fails("[hooks] is gone from config.toml, and what it wrote is still here",
                   "check")

    def test_a_folder_outside_the_repository(self):
        (self.tmp / "outside").mkdir()
        (self.repo / ".agents").mkdir()
        (self.repo / ".agents/hooks").symlink_to(self.tmp / "outside")
        self.fails("outside the repository", "hooks", "sync")


class RulesTest(HooksBase):
    def setUp(self):
        super().setUp()
        self.table('[rules]\ntopics = ["nix"]\n')

    def test_a_rule_beside_those_of_the_repository(self):
        write(self.repo / ".agents/rules/nix.md", "mine\n")
        (self.repo / ".claude").mkdir()
        (self.repo / ".claude/rules").symlink_to("../.agents/rules")
        self.save()
        said = self.sync("rules")
        self.assertIn(".agents/rules/nix.md is about the same", said)
        self.assertEqual((self.repo / ".agents/rules/nix.md").read_text(), "mine\n")
        text = (self.repo / ".agents/rules/helen/nix.md").read_text()
        self.assertTrue(text.startswith(
            '---\npaths:\n  - "**/*.nix"\n---\n<!-- Written'))
        self.assertIn("# Nix\n\nText.\n", text)
        self.assertNotIn("#:", text)
        self.ok("rules", "check")

    def test_without_a_rules_folder(self):
        self.sync("rules")
        self.assertTrue((self.repo / ".claude/rules/helen/nix.md").is_file())


class ShippedTest(HooksBase):
    def test_every_rule_has_paths_and_every_hook_runs(self):
        for kind, listing in (("rules", "topics"), ("hooks", "scripts")):
            folder = ROOT / "managed-files" / kind
            names = sorted(path.stem for path in folder.iterdir())
            self.assertTrue(names)
            self.table(f"[{kind}]\n{listing} = {json.dumps(names)}\n")
            self.ok(kind, "sync", "--from", str(ROOT))
        for path in (self.repo / ".claude/rules/helen").iterdir():
            self.assertRegex(path.read_text(), r'\A---\npaths:\n  - "')
        self.assertIn("git-guard-pretooluse.sh", self.settings.read_text())


if __name__ == "__main__":
    unittest.main()
