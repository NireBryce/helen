"""scripts/update_pins.py, against a stand-in for `gh`."""
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.test_actions import step_script
from tests.test_helen import ENV, git, write

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "scripts/update_pins.py"
OLD, NEW, NEWER, MAJOR, FIRST, SECOND = (digit * 40 for digit in "123456")
GH = """\
#!%s
import json, os, sys
answers = json.load(open(os.environ["ANSWERS"]))
path = sys.argv[2]
if path not in answers:
    print("HTTP 404: " + path, file=sys.stderr)
    sys.exit(1)
print(json.dumps(answers[path]))
""" % sys.executable


def ago(days):
    moment = datetime.now(timezone.utc) - timedelta(days=days)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def release(version, days, **more):
    return {"tag_name": version, "published_at": ago(days), "draft": False,
            "prerelease": False, **more}


def advisory(affected, fixed="v1.3.0", name="some/action", **more):
    return {"ghsa_id": "GHSA-aaaa", "html_url": "https://github.com/advisories/GHSA-aaaa",
            "published_at": ago(1), "withdrawn_at": None, "vulnerabilities": [
                {"package": {"ecosystem": "actions", "name": name},
                 "vulnerable_version_range": affected,
                 "first_patched_version": fixed}], **more}


class UpdatePinsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(temporary.name)
        (self.tmp / "gh").write_text(GH)
        (self.tmp / "gh").chmod(0o755)
        self.pins = self.tmp / "pins.toml"
        self.pins.write_text(f'# A comment.\n["some/action"]\ncommit = "{OLD}"\n'
                             'version = "v1.2.0"\n')
        self.answers = {}
        self.answer("tj-actions/changed-files", [],
                    [advisory("<= 45.0.7", "v46.0.1", "tj-actions/changed-files")])
        self.answer("some/action", [release("v1.2.0", 90)])
        self.tag("v1.2.0", OLD)

    def answer(self, name, releases, advisories=()):
        self.answers[f"repos/{name}"] = {"default_branch": "main"}
        self.answers[f"repos/{name}/releases?per_page=100"] = releases
        self.answers[f"advisories?ecosystem=actions&affects={name}&per_page=100"] = \
            list(advisories)

    def tag(self, version, commit, on_main=True, name="some/action"):
        self.answers[f"repos/{name}/commits/{version}"] = {"sha": commit}
        self.answers[f"repos/{name}/compare/main...{commit}"] = {
            "status": "behind" if on_main else "diverged"}

    def run_(self, *args):
        (self.tmp / "answers.json").write_text(json.dumps(self.answers))
        return subprocess.run(
            [sys.executable, str(TOOL), *args, "--pins", str(self.pins)],
            capture_output=True, text=True,
            env={**os.environ, "PATH": f"{self.tmp}:{os.environ['PATH']}",
                 "ANSWERS": str(self.tmp / "answers.json")})

    def ok(self, *args):
        result = self.run_(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def fails(self, text, *args):
        result = self.run_(*args)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(text, result.stdout + result.stderr)

    def version(self, name="some/action"):
        pin = tomllib.loads(self.pins.read_text())[name]
        return pin["version"], pin["commit"]


class RoutineTest(UpdatePinsTest):
    def test_the_newest_release_that_is_old_enough(self):
        self.answer("some/action", [release("v1.4.0", 9), release("v1.3.0", 11),
                                    release("v1.2.0", 90)])
        self.tag("v1.3.0", NEW)
        self.tag("v1.4.0", NEWER)
        said = self.ok("routine", "--write")
        self.assertIn("some/action v1.2.0 -> v1.3.0", said)
        self.assertEqual(self.version(), ("v1.3.0", NEW))
        self.assertTrue(self.pins.read_text().startswith("# A comment.\n"))

    def test_the_number_of_days(self):
        self.answer("some/action", [release("v1.4.0", 9)])
        self.tag("v1.4.0", NEWER)
        self.assertIn("v1.4.0", self.ok("routine", "--days", "5"))
        self.assertNotIn("v1.4.0", self.ok("routine"))

    def test_it_writes_only_when_asked(self):
        self.answer("some/action", [release("v1.3.0", 11)])
        self.tag("v1.3.0", NEW)
        self.ok("routine")
        self.assertEqual(self.version(), ("v1.2.0", OLD))

    def test_another_major_version_is_for_a_person(self):
        self.answer("some/action", [release("v2.0.0", 30), release("v1.3.0", 30)])
        self.tag("v1.3.0", NEW)
        self.tag("v2.0.0", MAJOR)
        self.assertNotIn("v2.0.0", self.ok("routine"))
        said = self.ok("review", "--write")
        self.assertIn("some/action v1.2.0 -> v2.0.0", said)
        self.assertEqual(self.version(), ("v2.0.0", MAJOR))

    def test_what_is_not_a_release_to_take(self):
        self.answer("some/action", [release("v1.9.0", 30, draft=True),
                                    release("v1.8.0", 30, prerelease=True),
                                    release("v1", 30), release("nightly", 30),
                                    release("v1.1.0", 30)])
        self.assertIn("nothing to change", self.ok("routine"))

    def test_a_release_that_is_not_on_the_main_branch(self):
        self.answer("some/action", [release("v1.3.0", 30)])
        self.tag("v1.3.0", NEW, on_main=False)
        self.fails("v1.3.0 is not on the main branch", "routine", "--write")
        self.assertEqual(self.version(), ("v1.2.0", OLD))

    def test_a_release_with_an_advisory_is_passed_over(self):
        self.answer("some/action", [release("v1.4.0", 20), release("v1.3.0", 30)],
                    [advisory("= 1.4.0", None)])
        self.tag("v1.3.0", NEW)
        self.tag("v1.4.0", NEWER)
        self.ok("routine", "--write")
        self.assertEqual(self.version(), ("v1.3.0", NEW))

    def test_a_tag_that_moved(self):
        self.tag("v1.2.0", NEWER)
        self.fails("the tag v1.2.0 is not at the pinned commit any more", "routine")

    def test_one_action_that_cannot_be_read_does_not_hide_the_others(self):
        self.pins.write_text(self.pins.read_text()
                             + f'\n["gone/action"]\ncommit = "{OLD}"\n'
                               'version = "v1.0.0"\n')
        self.answer("some/action", [release("v1.3.0", 30)])
        self.tag("v1.3.0", NEW)
        self.fails("gone/action: ", "routine", "--write")
        self.assertEqual(self.version(), ("v1.3.0", NEW))


class BranchTest(UpdatePinsTest):
    """An action that is pinned to a day of its main branch."""

    def setUp(self):
        super().setUp()
        self.pins.write_text(f'["some/action"]\ncommit = "{OLD}"\n'
                             f'version = "{ago(60)[:10]}"\n')
        self.answers["repos/some/action/pulls?state=closed&base=main&sort=updated"
                     "&direction=desc&per_page=100"] = [
            {"merged_at": ago(3), "merge_commit_sha": NEWER},
            {"merged_at": None, "merge_commit_sha": MAJOR},
            {"merged_at": ago(20), "merge_commit_sha": SECOND},
            {"merged_at": ago(12), "merge_commit_sha": NEW}]
        for commit in (NEW, NEWER, SECOND):
            self.answers[f"repos/some/action/compare/main...{commit}"] = {
                "status": "behind"}
            self.answers[f"repos/some/action/compare/{OLD}...{commit}"] = {
                "status": "ahead"}

    def test_the_newest_merge_that_is_old_enough_is_for_a_person(self):
        self.assertIn("nothing to change", self.ok("routine"))
        self.ok("review", "--write")
        self.assertEqual(self.version(), (ago(12)[:10], NEW))

    def test_a_merge_before_the_pin(self):
        self.answers[f"repos/some/action/compare/{OLD}...{NEW}"] = {"status": "behind"}
        self.assertIn("nothing to change", self.ok("review"))

    def test_an_advisory_since_that_day(self):
        self.answer("some/action", [], [advisory("< 9", None)])
        self.fails("GHSA-aaaa", "security")


class SecurityTest(UpdatePinsTest):
    def test_the_release_that_fixes_it_does_not_wait(self):
        self.answer("some/action", [release("v2.0.0", 1), release("v1.3.1", 0),
                                    release("v1.3.0", 1)],
                    [advisory(">= 1.0.0, < 1.3.0")])
        for version, commit in (("v2.0.0", MAJOR), ("v1.3.1", NEWER), ("v1.3.0", NEW)):
            self.tag(version, commit)
        said = self.ok("security", "--write")
        self.assertIn("https://github.com/advisories/GHSA-aaaa", said)
        # The smallest step out of it is the one with the least that is new.
        self.assertEqual(self.version(), ("v1.3.0", NEW))

    def test_a_version_that_no_advisory_names(self):
        for affected in ("< 1.2.0", "<= 1.1.9", "> 1.2.0", "= 1.1.0",
                         ">= 1.3.0, < 1.4.0"):
            self.answer("some/action", [release("v1.3.0", 1)], [advisory(affected)])
            with self.subTest(affected=affected):
                self.assertIn("nothing to change", self.ok("security"))

    def test_an_advisory_that_was_withdrawn_or_is_about_another_action(self):
        self.answer("some/action", [release("v1.3.0", 1)],
                    [advisory("< 1.3.0", withdrawn_at=ago(0)),
                     advisory("< 1.3.0", name="some/action-two")])
        self.assertIn("nothing to change", self.ok("security"))

    def test_when_no_advisory_can_be_found_at_all(self):
        self.answer("tj-actions/changed-files", [])
        self.fails("the advisories do not name", "security")
        self.assertIn("nothing to change", self.ok("routine"))

    def test_no_release_fixes_it(self):
        self.answer("some/action", [release("v1.2.0", 90)], [advisory("<= 1.2.0", None)])
        self.fails("no release fixes it yet", "security")

    def test_a_range_that_cannot_be_read_counts(self):
        self.answer("some/action", [release("v1.3.0", 1)], [advisory("before x")])
        self.fails("cannot read", "security")

    def test_helens_own_workflows(self):
        folder = self.tmp / "workflows"
        folder.mkdir()
        text = (f"steps:\n  - uses: some/action@{FIRST} # v1.1.0\n"
                f"  - uses: 'some/action/below@{FIRST}'\n  - uses: odd/one@{FIRST}\n"
                f"  # - uses: some/action@{FIRST}\n  - uses: some/action@v1\n")
        (folder / "check.yml").write_text(text)
        own = ("own", "--workflows", str(folder))
        self.fails("check.yml: some/action is not at v1.2.0", *own)
        self.assertEqual((folder / "check.yml").read_text(), text)
        self.ok(*own, "--write")
        self.assertEqual((folder / "check.yml").read_text(),
                         f"steps:\n  - uses: some/action@{OLD} # v1.2.0\n"
                         f"  - uses: 'some/action/below@{OLD}' # v1.2.0\n"
                         f"  - uses: odd/one@{FIRST}\n  # - uses: some/action@{FIRST}\n"
                         f"  - uses: some/action@{OLD} # v1.2.0\n")
        self.assertIn("nothing to change", self.ok(*own))

    def test_the_step_of_the_workflow_goes_on_when_something_needs_a_person(self):
        script = step_script(ROOT / ".github/workflows/update-pins.yml", "Look for versions")
        write(self.tmp / "python3", "#!/bin/sh\necho changed >> managed-files/actions/pins.toml\n"
              "echo 'for a person: x'\nexit 1\n")
        (self.tmp / "python3").chmod(0o755)
        repo = self.tmp / "repo"
        write(repo / "managed-files/actions/pins.toml", "[pins]\n")
        git(repo, "init", "-q")
        git(repo, "add", "-A")
        result = subprocess.run(["bash", "-e", "-c", script], cwd=repo, capture_output=True,
                                text=True, env={
            **ENV, "PATH": f"{self.tmp}:{os.environ['PATH']}", "LANE": "security",
            "GITHUB_REPOSITORY_OWNER": "me", "GITHUB_OUTPUT": str(self.tmp / "output"),
            "GITHUB_STEP_SUMMARY": str(self.tmp / "summary")})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.tmp / "output").read_text(), "status=1\nchanged=yes\n")
        self.assertEqual((self.tmp / "summary").read_text(), "for a person: x\n")

    def test_the_workflows_of_other_repositories(self):
        workflow = (f"steps:\n  - uses: other/thing@{FIRST} # v3.1.0\n"
                    f"  - uses: other/thing/below@{FIRST} # v3.1.0\n"
                    f"  - uses: odd/one@{FIRST}\n")
        self.answers["repos/me/mine/contents/.github/workflows"] = [
            {"name": "check.yml", "path": ".github/workflows/check.yml"},
            {"name": "notes.md", "path": ".github/workflows/notes.md"}]
        self.answers["repos/me/mine/contents/.github/workflows/check.yml"] = {
            "content": __import__("base64").b64encode(workflow.encode()).decode()}
        self.answer("other/thing", [], [advisory("< 3.2.0", "v3.2.0", "other/thing")])
        self.answer("odd/one", [])
        self.fails("me/mine: other/thing v3.1.0 in check.yml", "security",
                   "--also", "me/mine")
        self.answer("other/thing", [], [advisory("< 3.0.0", "v3.0.0", "other/thing")])
        self.ok("security", "--also", "me/mine")


if __name__ == "__main__":
    unittest.main()
