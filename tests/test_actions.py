"""`helen.py actions`, against a throwaway helen and throwaway repositories."""
import itertools
import json
import os
import re
import subprocess
import textwrap
import tomllib
import unittest
from pathlib import Path

from tests.test_helen import ENV, Base, git, write

ROOT = Path(__file__).resolve().parent.parent
ONE, TWO, THREE = "1" * 40, "2" * 40, "3" * 40
PINS = (f'["actions/checkout"]\ncommit = "{ONE}"\nversion = "v7.0.1"\n'
        f'["some/action"]\ncommit = "{TWO}"\nversion = "2026-01-02"\n')
TEMPLATE = """\
#: about: does a thing each week
#: base = ""
#: flakes = ["."]
#: loud = false
#: needs: the secret for @base@
#: if loud
#: needs: a louder repository
#: end
name: weekly
jobs:
  one:
    strategy:
      matrix:
        flake: @flakes@
    steps:
      - uses: actions/checkout@helen
        with:
          ref: '@base@'
      - uses: "some/action/below@helen"
      - run: echo ${{ matrix.flake }}
#: if loud
      - run: echo LOUD
#: end
"""


def step_script(path, name):
    """The shell text of the step with this name in a workflow."""
    step = path.read_text().split(f"- name: {name}\n")[1]
    lines = step.split("run: |\n")[1].split("\n")
    indent = len(lines[0]) - len(lines[0].lstrip())
    script = itertools.takewhile(
        lambda line: not line.strip() or line.startswith(" " * indent), lines)
    return "\n".join(line[indent:] for line in script) + "\n"


class ActionsBase(Base):
    def setUp(self):
        super().setUp()
        write(self.source / "managed-files/actions/pins.toml", PINS)
        write(self.source / "managed-files/actions/workflows/weekly.yml", TEMPLATE)
        self.first = self.commit("actions")
        git(self.repo, "remote", "add", "origin", "https://github.com/me/mine")
        self.path = self.repo / ".github/workflows/weekly.yml"
        self.actions('workflows = ["weekly"]\n[actions.weekly]\nbase = "main"\n')

    def actions(self, text, skills="[]"):
        write(self.folder / "config.toml",
              f'skills = {skills}\nsource = "{self.source}"\n[actions]\n{text}')

    def key(self):
        """What `actions compare` says to pass to sync."""
        return re.search(r"--seen (\w+)", self.ok("actions", "compare"))[1]

    def workflow(self, name, text):
        write(self.repo / f".github/workflows/{name}.yml", text)

    def save(self):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "x")


class SyncActionsTest(ActionsBase):
    def test_writes_a_workflow_and_checks_it(self):
        said = self.ok("actions", "sync")
        self.assertIn("wrote .github/workflows/weekly.yml", said)
        self.assertIn("left to do: the secret for main", said)
        self.assertNotIn("louder", said)
        text = self.path.read_text()
        for line in ('        flake: ["."]\n', "          ref: 'main'\n",
                     f"      - uses: actions/checkout@{ONE} # v7.0.1\n",
                     f"      - uses: some/action/below@{TWO} # 2026-01-02\n",
                     "      - run: echo ${{ matrix.flake }}\n"):
            self.assertIn(line, text)
        for absent in ("#:", "LOUD", "@base@", "@helen"):
            self.assertNotIn(absent, text)
        self.assertIn("helen.py actions sync", text.splitlines()[0])
        self.assertIn("ok: 1 workflow(s)", self.ok("actions", "check"))

    def test_settings_change_the_file(self):
        self.actions('workflows = ["weekly"]\n[actions.weekly]\nbase = "dev"\n'
                     'flakes = ["a", "b/c"]\nloud = true\n')
        self.assertIn("a louder repository", self.ok("actions", "sync"))
        text = self.path.read_text()
        self.assertIn('flake: ["a", "b/c"]', text)
        self.assertIn("LOUD", text)

    def test_settings_it_refuses(self):
        for settings, message in (
                ("", "set `base`"), ('base = ""', "set `base`"),
                ("base = 1", "wrong type"), ('base = "x"\nother = 1', "takes only"),
                ('base = "a\'b"', "cannot be used"),
                ('base = "a\\nb"', "cannot be used"),
                ('base = "a${{ secrets.X }}"', "cannot be used"),
                ('base = "x"\nflakes = ["a\\"b"]', "cannot be used"),
                ('base = "x"\nflakes = []', "set `flakes`"),
                ('base = "x"\nloud = 1', "wrong type")):
            with self.subTest(settings=settings):
                self.actions(f'workflows = ["weekly"]\n[actions.weekly]\n{settings}\n')
                self.fails(message, "actions", "sync")
                self.assertFalse(self.path.exists())

    def test_config_it_refuses(self):
        for text, message in (
                ("workflows = 'weekly'\n", "list of workflow names"),
                ('workflows = ["../x"]\n', "list of workflow names"),
                ('workflows = ["absent"]\n', "no workflow named absent"),
                ('workflows = ["weekly"]\nother = 1\n', "takes only"),
                ('workflows = []\n[actions.weekly]\nbase = "x"\n', "not listed"),
                ('workflows = []\nsource = "-x"\n', "source"),
                ('workflows = []\npins = "yes"\n', "wrong type")):
            with self.subTest(text=text):
                self.actions(text)
                self.fails(message, "actions", "sync")
        self.configure()
        self.fails("no [actions] table", "actions", "sync")

    def test_a_workflow_of_the_repository_is_not_overwritten(self):
        self.workflow("weekly", "mine\n")
        self.fails("the last commit does not hold", "actions", "sync", "--seen",
                   self.key())
        self.save()
        self.fails("changes what this repository has", "actions", "sync")
        self.assertEqual(self.path.read_text(), "mine\n")
        self.assertIn("git show HEAD:.github/workflows/weekly.yml",
                      self.ok("actions", "sync", "--seen", self.key()))
        self.assertIn("name: weekly", self.path.read_text())

    def test_an_edited_workflow(self):
        self.ok("actions", "sync")
        self.path.write_text(self.path.read_text() + "# mine\n")
        self.fails("edited: .github/workflows/weekly.yml", "actions", "check")
        self.fails("refusing to overwrite", "actions", "sync")
        self.ok("actions", "sync", "--force")
        self.assertNotIn("# mine", self.path.read_text())

    def test_check_finds_a_config_that_was_not_synced(self):
        self.ok("actions", "sync")
        self.actions('workflows = ["weekly"]\n[actions.weekly]\nbase = "dev"\n')
        self.fails("[actions] changed since the last sync", "actions", "check")
        self.path.unlink()
        self.fails("missing: .github/workflows/weekly.yml", "actions", "check")

    def test_a_workflow_that_is_not_listed_any_more_is_removed(self):
        self.ok("actions", "sync")
        self.workflow("own", "name: own\n")
        self.actions("workflows = []\n")
        self.assertIn("removed .github/workflows/weekly.yml",
                      self.ok("actions", "sync"))
        self.assertFalse(self.path.exists())
        self.assertTrue((self.repo / ".github/workflows/own.yml").exists())
        self.ok("actions", "check")

    def test_stays_on_the_locked_commit_until_update(self):
        self.ok("actions", "sync")
        write(self.source / "managed-files/actions/pins.toml", PINS.replace(ONE, THREE))
        self.commit("newer")
        self.ok("actions", "sync")
        self.assertIn(ONE, self.path.read_text())
        self.ok("actions", "sync", "--update")
        self.assertIn(THREE, self.path.read_text())

    def test_the_other_commands_leave_it_alone_and_check_covers_it(self):
        self.actions('workflows = ["weekly"]\n[actions.weekly]\nbase = "main"\n',
                     skills='["one"]')
        self.ok("sync")
        self.assertFalse(self.path.exists())
        self.fails("[actions] was never synced", "check")
        self.ok("actions", "sync")
        self.ok("sync")
        self.ok("check", tool=self.folder / "helen.py")
        self.path.write_text("x")
        self.fails("edited: .github/workflows/weekly.yml", "check")

    def test_a_local_checkout_as_the_source(self):
        write(self.source / "managed-files/actions/workflows/weekly.yml",
              TEMPLATE + "      - run: echo NEW\n")
        self.ok("actions", "sync", "--from", str(self.source))
        self.assertIn("NEW", self.path.read_text())
        self.fails("uncommitted edits", "actions", "check")


class CompareTest(ActionsBase):
    MINE = """\
# A comment: secrets.IGNORED
name: weekly
on:
  workflow_dispatch:
  schedule:
    - cron: '0 9 * * 1' # Mondays
permissions:
  contents: write
jobs:
  old-job:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        include:
          - branch: dev-branch
    steps:
      - uses: actions/checkout@v4
        with:
          ref: main
          fetch-depth: 0
      - uses: some/action@v1
        with:
          branch: my_branch
          body: |
            Read it first.
      - env:
          TOKEN: ${{ secrets.MY_TOKEN }}
        run: |
          echo "::warning title=It expires::soon"
          gh issue create --title "x"
"""

    def setUp(self):
        super().setUp()
        self.path.parent.mkdir(parents=True)
        self.path.write_text(self.MINE)
        write(self.repo / "docs/a.md", "See `weekly.yml`, on `my_branch`.\n")
        self.save()

    def test_it_says_what_each_one_does(self):
        said = self.ok("actions", "compare")
        only_mine, both = said.split("only in this repository's:")[1].split(
            "only in the new one:")
        for behavior in ("starts on: schedule", "cron: 0 9 * * 1",
                         "permission: contents: write (every job)",
                         "job: old-job", "secret: MY_TOKEN",
                         "actions/checkout fetch-depth: 0",
                         "matrix branch: dev-branch",
                         "some/action branch: my_branch",
                         "some/action body: Read it first.",
                         "message: warning: It expires",
                         "command: gh issue create"):
            self.assertIn(f"  - {behavior}\n", only_mine)
        self.assertIn("  + job: one\n", both)
        self.assertIn("  + matrix flake: .\n", both)
        # What both do is not a difference, and neither is a comment or a version.
        for same in ("actions/checkout ref: main", "IGNORED", "v7.0.1",
                     "uses: actions/checkout"):
            self.assertNotIn(same, only_mine + both.split("named in")[0])

    def test_it_names_the_places_that_describe_the_old_one(self):
        said = self.ok("actions", "compare")
        self.assertIn("docs/a.md:1:See `weekly.yml`, on `my_branch`.", said)

    def test_it_changes_nothing(self):
        self.ok("actions", "compare")
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")
        self.assertEqual(self.path.read_text(), self.MINE)
        self.assertFalse((self.folder / "actions-lock.json").exists())

    def test_the_key_is_for_what_was_shown(self):
        key = self.key()
        self.path.write_text(self.MINE.replace("old-job", "new-job"))
        self.save()
        self.fails("changes what this repository has", "actions", "sync", "--seen",
                   key)
        self.ok("actions", "sync", "--seen", self.key())
        # What sync wrote needs no key again, with the same or a newer source.
        write(self.source / "managed-files/actions/pins.toml", PINS.replace(ONE, THREE))
        self.commit("newer")
        self.ok("actions", "sync", "--update")

    def test_nothing_to_compare(self):
        self.path.unlink()
        said = self.ok("actions", "compare")
        self.assertIn("nothing that this repository has changes", said)
        self.assertNotIn("--seen", said)

    def test_dependabot_that_changes_the_same_versions(self):
        write(self.repo / ".github/dependabot.yml",
              "updates:\n  - package-ecosystem: github-actions\n")
        self.assertIn("Dependabot", self.ok("actions", "compare"))
        self.actions('workflows = ["weekly"]\npins = false\n[actions.weekly]\n'
                     'base = "main"\n')
        # Dependabot reads the workflow that sync writes too.
        self.assertIn('add ".github/workflows/weekly.yml" to `exclude-paths`',
                      self.ok("actions", "compare"))
        write(self.repo / ".github/dependabot.yml",
              "updates:\n  - package-ecosystem: github-actions\n"
              "    exclude-paths:\n      - .github/workflows/weekly.yml\n")
        self.assertNotIn("Dependabot", self.ok("actions", "compare"))


class PinsTest(ActionsBase):
    OWN = ("jobs:\n  a:\n    steps:\n      - uses: actions/checkout@v4\n"
           "      - uses: 'actions/checkout@v4' # old\n"
           "      # - uses: actions/checkout@v3\n"
           "      - uses: ./.github/actions/mine\n"
           "      - uses: docker://alpine:3\n")

    def test_the_versions_in_the_other_workflows(self):
        self.actions("workflows = []\n")
        self.workflow("check", self.OWN)
        self.fails("changes what this repository has", "actions", "sync")
        self.assertEqual((self.repo / ".github/workflows/check.yml").read_text(),
                         self.OWN)
        said = self.ok("actions", "compare")
        self.assertIn("check.yml: actions/checkout v4 -> v7.0.1, another major "
                      "version (2 uses)", said)
        self.assertIn("pinned 2 use(s) in .github/workflows/check.yml",
                      self.ok("actions", "sync", "--seen", self.key()))
        text = (self.repo / ".github/workflows/check.yml").read_text()
        self.assertEqual(text.count(f"actions/checkout@{ONE} # v7.0.1\n"), 2)
        self.assertIn("# - uses: actions/checkout@v3\n", text)
        self.assertIn("docker://alpine:3", text)
        self.ok("actions", "check")
        self.workflow("check", text.replace(ONE, THREE))
        self.fails("actions/checkout is not at the version in the lock",
                   "actions", "check")

    def test_an_action_that_no_pin_names(self):
        self.actions("workflows = []\n")
        self.workflow("check", "steps:\n  - uses: other/thing@v1\n")
        said = self.ok("actions", "sync")
        self.assertIn("other/thing@v1 is not pinned to a commit", said)
        self.fails("check.yml:2: other/thing@v1 is not pinned to a commit",
                   "actions", "check")
        self.workflow("check", f"steps:\n  - uses: other/thing@{THREE}\n")
        self.ok("actions", "check")

    def test_pins_can_be_left_to_the_repository(self):
        self.actions("workflows = []\npins = false\n")
        self.workflow("check", self.OWN)
        self.ok("actions", "sync")
        self.ok("actions", "check")
        self.assertEqual((self.repo / ".github/workflows/check.yml").read_text(),
                         self.OWN)


class OtherSourcesTest(ActionsBase):
    def other(self, **files):
        """A repository to take workflows from, that `me/theirs` stands for."""
        other = self.tmp / "theirs"
        for name, text in files.items():
            write(other / f".github/workflows/{name}.yml", text)
        git(other, "init", "-q", "-b", "main")
        git(other, "add", "-A")
        git(other, "commit", "-qm", "x")
        return other

    def test_another_repository(self):
        other = self.other(
            check=f"steps:\n  - uses: actions/checkout@{THREE} # v9\n",
            spare="name: spare\n")
        self.actions('source = "me/theirs"\nworkflows = ["check"]\n')
        self.workflow("own", "steps:\n  - uses: actions/checkout@v4\n")
        said = self.ok("actions", "compare", "--from", str(other))
        self.ok("actions", "sync", "--from", str(other), "--seen",
                re.search(r"--seen (\w+)", said)[1])
        text = (self.repo / ".github/workflows/check.yml").read_text()
        self.assertTrue(text.endswith(
            f"steps:\n  - uses: actions/checkout@{THREE} # v9\n"), text)
        self.assertIn("from me/theirs", text.splitlines()[0])
        self.assertIn(f"checkout@{THREE} # v9",
                      (self.repo / ".github/workflows/own.yml").read_text())
        self.assertFalse((self.repo / ".github/workflows/spare.yml").exists())
        self.ok("actions", "check")

    def test_another_repository_with_what_cannot_be_copied(self):
        for name, text, message in (
                ("loose", "steps:\n  - uses: some/action@v1\n", "not pinned"),
                ("local", "steps:\n  - uses: ./.github/actions/x\n",
                 "a file of its own repository")):
            with self.subTest(name=name):
                other = self.other(**{name: text})
                self.actions(f'source = "me/theirs"\nworkflows = ["{name}"]\n')
                self.fails(message, "actions", "sync", "--from", str(other))

    def test_another_repository_takes_no_settings(self):
        other = self.other(check="name: check\n")
        self.actions('source = "me/theirs"\nworkflows = ["check"]\n'
                     '[actions.check]\nbase = "x"\n')
        self.fails("takes no settings", "actions", "sync", "--from", str(other))

    def test_somebody_elses_repository_has_to_be_named_twice(self):
        self.actions('source = "them/theirs"\nworkflows = []\n')
        self.fails("them/theirs belongs to another owner", "actions", "sync")
        other = self.other(check="name: check\n")
        self.actions('source = "them/theirs"\ntrusted = ["them/theirs"]\n'
                     'workflows = ["check"]\n')
        self.ok("actions", "sync", "--from", str(other))

    def test_a_written_file(self):
        write(self.repo / "ci/setup.toml",
              '[workflows]\nweekly = "templates/w.yml"\n[pins]\n'
              + PINS.replace('["', '[pins."'))
        write(self.repo / "ci/templates/w.yml", TEMPLATE)
        self.actions('source = "ci/setup.toml"\nworkflows = ["weekly"]\n'
                     '[actions.weekly]\nbase = "main"\n')
        self.ok("actions", "sync")
        self.assertIn(f"checkout@{ONE}", self.path.read_text())
        self.assertIn("from ci/setup.toml", self.path.read_text())
        self.ok("actions", "check")
        write(self.repo / "ci/setup.toml", '[workflows]\nweekly = "../../x.yml"\n')
        self.fails("outside the repository", "actions", "sync")
        self.actions('source = "ci/absent.toml"\nworkflows = []\n')
        self.fails("ci/absent.toml", "actions", "sync")


class ShippedTest(ActionsBase):
    """What helen itself holds in managed-files/actions/."""
    USES = re.compile(r"uses: ([\w.-]+/[\w.-]+)\S*@(\S+)")

    def shipped(self, settings):
        git(self.repo, "remote", "set-url", "origin", "https://github.com/me/x")
        self.actions('workflows = ["update-flake-lock"]\n'
                     f'[actions.update-flake-lock]\n{settings}')
        said = self.ok("actions", "sync", "--from", str(ROOT))
        return (self.repo / ".github/workflows/update-flake-lock.yml"
                ).read_text(), said

    def test_the_pins_are_commits(self):
        pins = tomllib.loads((ROOT / "managed-files/actions/pins.toml").read_text())
        for name, pin in pins.items():
            with self.subTest(name=name):
                self.assertRegex(pin["commit"], r"^[0-9a-f]{40}$")
                self.assertRegex(pin["version"],
                                 r"^(v\d+\.\d+\.\d+|20\d\d-\d\d-\d\d)$")

    def test_update_flake_lock(self):
        text, said = self.shipped('base = "dev"\nflakes = ["flake"]\n')
        self.assertNotIn("gh pr merge", text)
        self.assertNotIn("Allow auto-merge", said)
        self.assertIn("FLAKE_LOCK_TOKEN", said)
        self.assertTrue(all(re.fullmatch("[0-9a-f]{40}", ref)
                            for _, ref in self.USES.findall(text)))
        self.assertEqual(re.findall(r"@[a-z-]+@", text), [])

    def test_update_flake_lock_when_github_does_not_answer(self):
        self.shipped('base = "main"\n')
        script = step_script(self.repo / ".github/workflows/update-flake-lock.yml",
                             "Check that the token works, and when it expires")
        write(self.tmp / "bin/curl", "#!/bin/sh\nexit 6\n")
        (self.tmp / "bin/curl").chmod(0o755)
        result = subprocess.run(["bash", "-e", "-c", script], capture_output=True, text=True,
                                env={**ENV, "PATH": f"{self.tmp / 'bin'}:{os.environ['PATH']}",
                                     "TOKEN": "x", "REPO": "me/mine",
                                     "GITHUB_OUTPUT": str(self.tmp / "output")})
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual((self.tmp / "output").read_text(), "state=unanswered\n")

    def test_update_flake_lock_keeps_the_names_that_a_repository_has(self):
        text, _ = self.shipped(
            'base = "dev"\nflakes = ["flake"]\nbranch = "update_flake_lock_action"\n'
            'issue-title = "update-flake-lock: weekly lock PR needs attention"\n'
            'review = """\nRead `the diff` first.\n\nThen "merge" it: $5."""\n')
        self.assertIn("branch: update_flake_lock_action${{ strategy.job-total > 1",
                      text)
        self.assertIn(
            "TITLE: 'update-flake-lock: weekly lock PR needs attention'", text)
        self.assertIn('\n            Read `the diff` first.\n\n'
                      '            Then "merge" it: $5.\n', text)
        for message in ("::error title=", "::warning title=", "::notice title="):
            self.assertIn(message, text)

    def test_a_command_after_the_update(self):
        plain, _ = self.shipped('base = "dev"\n')
        self.assertNotIn("Finish the update", plain)
        text, _ = self.shipped('base = "dev"\nafter-update = """\npython3 make.py\n'
                               'python3 other.py"""\n')
        self.assertIn("\n          python3 make.py\n          python3 other.py\n", text)
        command, push = (text.split(f"- name: {name}")[1].split("      - ")[0]
                         for name in ("Finish the update", "Push what that changed"))
        # The command never has the token.
        self.assertNotIn("secrets.", command)
        self.assertIn("secrets.FLAKE_LOCK_TOKEN", push)

    def test_what_the_command_changed_is_pushed(self):
        text, _ = self.shipped('base = "dev"\nafter-update = "true"\n')
        script = textwrap.dedent(text.split("- name: Push what that changed")[1]
                                 .split("        run: |\n")[1].split("\n\n  #")[0])
        origin, work, tools = (self.tmp / name for name in ("origin", "work", "tools"))
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(origin))
        git(self.tmp, "clone", "-q", str(origin), str(work))
        write(work / "file", "old\n")
        git(work, "add", "-A")
        git(work, "commit", "-qm", "one")
        git(work, "push", "-q", "origin", "HEAD:refs/heads/lock")
        # The real `gh` would ask GitHub for the commit of the pull request.
        write(tools / "gh", '#!/bin/sh\ncase "$1" in pr) git -C "$ORIGIN" rev-parse lock'
              ';; *) exit 0;; esac\n')
        (tools / "gh").chmod(0o755)
        env = {**ENV, "PATH": f"{tools}:{os.environ['PATH']}", "ORIGIN": str(origin),
               "REPO": "me/mine", "BRANCH": "lock", "PR": "1", "GH_TOKEN": "x",
               "GIT_CONFIG_COUNT": "1",
               "GIT_CONFIG_KEY_0": f"url.{origin}.insteadOf",
               "GIT_CONFIG_VALUE_0": "https://github.com/me/mine"}

        def push():
            result = subprocess.run(["bash", "-e", "-c", script], cwd=work, env=env,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            return git(origin, "log", "--format=%an %s", "lock").splitlines()

        self.assertEqual(len(push()), 1)
        write(work / "file", "new\n")
        write(work / "added", "x\n")
        # A hook that the command left behind does not run.
        write(work / ".git/hooks/pre-commit", "#!/bin/sh\nexit 1\n")
        (work / ".git/hooks/pre-commit").chmod(0o755)
        self.assertEqual(push()[0], "github-actions[bot] chore: finish the update of "
                         "the flake inputs")
        self.assertEqual(git(origin, "show", "--name-only", "--format=", "lock"),
                         "added\nfile")

    def test_a_text_that_would_be_an_expression(self):
        self.actions('workflows = ["update-flake-lock"]\n[actions.update-flake-lock]\n'
                     'base = "dev"\nreview = "a ${{ secrets.X }}"\n')
        self.fails("cannot be used", "actions", "sync", "--from", str(ROOT))

    def test_update_flake_lock_that_merges(self):
        text, said = self.shipped('base = "dev"\nauto-merge = true\n')
        self.assertIn("--auto --rebase --match-head-commit", text)
        self.assertIn("Allow auto-merge", said)
        merge = text[text.index("Merge it once"):text.index("  notice:")]
        self.assertIn("secrets.FLAKE_LOCK_TOKEN", merge)
        self.assertNotIn("github.token", merge)

    def test_list(self):
        said = self.ok("actions", "list", tool=ROOT / "scripts/helen.py")
        self.assertIn("update-flake-lock\n  opens a pull request each week", said)
        self.assertIn("auto-merge = false", said)
        self.assertIn("actions/checkout v7.0.1", said)


class CheckReportTest(ActionsBase):
    def test_the_lock_records_where_it_came_from(self):
        self.ok("actions", "sync")
        lock = json.loads((self.folder / "actions-lock.json").read_text())
        self.assertEqual(lock["commit"], self.first)
        self.assertEqual(list(lock["files"]), [".github/workflows/weekly.yml"])


if __name__ == "__main__":
    unittest.main()
