"""`helen.py actions`, against a throwaway helen and throwaway repositories."""
import json
import re
import tomllib
import unittest
from pathlib import Path

from tests.test_helen import Base, git, write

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


class ActionsBase(Base):
    def setUp(self):
        super().setUp()
        write(self.source / "actions/pins.toml", PINS)
        write(self.source / "actions/workflows/weekly.yml", TEMPLATE)
        self.first = self.commit("actions")
        git(self.repo, "remote", "add", "origin", "https://github.com/me/mine")
        self.path = self.repo / ".github/workflows/weekly.yml"
        self.actions('workflows = ["weekly"]\n[actions.weekly]\nbase = "main"\n')

    def actions(self, text, skills="[]"):
        write(self.folder / "config.toml",
              f'skills = {skills}\nsource = "{self.source}"\n[actions]\n{text}')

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
        self.fails("already there and not made by sync", "actions", "sync")
        self.fails("the last commit does not hold", "actions", "sync", "--replace",
                   "weekly")
        self.assertEqual(self.path.read_text(), "mine\n")
        self.save()
        self.assertIn("git show HEAD:.github/workflows/weekly.yml",
                      self.ok("actions", "sync", "--replace", "weekly"))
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
        write(self.source / "actions/pins.toml", PINS.replace(ONE, THREE))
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
        write(self.source / "actions/workflows/weekly.yml",
              TEMPLATE + "      - run: echo NEW\n")
        self.ok("actions", "sync", "--from", str(self.source))
        self.assertIn("NEW", self.path.read_text())
        self.fails("uncommitted edits", "actions", "check")


class PinsTest(ActionsBase):
    OWN = ("jobs:\n  a:\n    steps:\n      - uses: actions/checkout@v4\n"
           "      - uses: 'actions/checkout@v4' # old\n"
           "      # - uses: actions/checkout@v3\n"
           "      - uses: ./.github/actions/mine\n"
           "      - uses: docker://alpine:3\n")

    def test_the_versions_in_the_other_workflows(self):
        self.actions("workflows = []\n")
        self.workflow("check", self.OWN)
        self.assertIn("pinned 2 use(s) in .github/workflows/check.yml",
                      self.ok("actions", "sync"))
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
        self.ok("actions", "sync", "--from", str(other))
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
    """What helen itself holds in actions/."""
    USES = re.compile(r"uses: ([\w.-]+/[\w.-]+)\S*@(\S+)")

    def shipped(self, settings):
        git(self.repo, "remote", "set-url", "origin", "https://github.com/me/x")
        self.actions('workflows = ["update-flake-lock"]\n'
                     f'[actions.update-flake-lock]\n{settings}')
        said = self.ok("actions", "sync", "--from", str(ROOT))
        return (self.repo / ".github/workflows/update-flake-lock.yml"
                ).read_text(), said

    def test_the_pins_are_commits(self):
        pins = tomllib.loads((ROOT / "actions/pins.toml").read_text())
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
