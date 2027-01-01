"""ship's ship.py, against real git repositories and a stand-in for GitHub."""
import importlib.util
import json
import os
import shutil
import re
import subprocess
import tempfile
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / ".agents/skills/ship/scripts/ship.py"
BRANCH = "feat/thing"
# Answers from state.json, and logs each request that changes something. A
# merge moves the base branch of the bare repository to a new commit.
FAKE_GH = '''#!/usr/bin/env python3
import json, subprocess, sys
from pathlib import Path
here = Path(__file__).parent
state = json.loads((here / "state.json").read_text())
method, path = sys.argv[3], sys.argv[4].split("repos/me/mine", 1)[1].strip("/")
fields = dict(word.split("=", 1) for word in sys.argv[6::2])
for flag, word in zip(sys.argv[5::2], sys.argv[6::2]):
    name, value = word.split("=", 1)
    if flag == "-F" and value.startswith("@"):
        fields[name] = Path(value[1:]).read_text()
def hub(*args):
    return subprocess.run(["git", "-C", str(here / "hub.git"), *args], check=True,
                          capture_output=True, text=True).stdout.strip()
def finish(answer):
    (here / "state.json").write_text(json.dumps(state))
    print(json.dumps(answer))
    sys.exit()
def fail(text):
    (here / "state.json").write_text(json.dumps(state))
    sys.exit("gh: " + text)
if method != "GET":
    with (here / "log").open("a") as log:
        log.write(f"{method} {path} {json.dumps(fields, sort_keys=True)}\\n")
pull = state["pull"]
if path in state["broken"]:
    fail("HTTP 502")
if path == "":
    finish({"default_branch": "main",
            "delete_branch_on_merge": state.get("delete_on_merge", False)})
if path.startswith("branches/"):
    finish({"protected": state.get("branch_is_protected", True)})
if path == "pulls/7/merge":
    if state["refuse_merge"]:
        fail("HTTP 405")
    head, base = fields["sha"], pull["base"]["ref"]
    if head != pull["head"]["sha"]:
        fail("HTTP 409")
    parents = ["-p", hub("rev-parse", base)]
    if fields["merge_method"] == "merge":
        parents += ["-p", head]
    made = hub("-c", "user.name=t", "-c", "user.email=t@example.invalid",
               "commit-tree", head + "^{tree}", *parents, "-m", "landed")
    hub("update-ref", "refs/heads/" + base, made)
    if state["auto_delete"]:
        hub("update-ref", "-d", "refs/heads/" + pull["head"]["ref"])
    pull.update(state="closed", merged=True, merge_commit_sha=made)
    if state.get("break_after_merge"):
        state["broken"].append("pulls/7")
    if state["lose_answer"]:
        fail("timeout")
    if state.get("behind_after_merge"):
        state["later"].append({"state": "open", "merged": False})
    finish({"merged": True, "sha": made})
if path == "pulls/7":
    later = state["later"].pop(0) if state["later"] else {}
    answer = json.loads(json.dumps(pull))
    state["checks"] = later.pop("checks", state["checks"])
    answer.update(later)
    finish(answer)
if path.startswith("issues/") and path.count("/") == 1:
    issue = state["issues"][path.split("/")[1]]
    if method == "PATCH":
        issue["state"] = fields["state"]
    finish(issue)
if method == "POST" and path == "pulls":
    made = {"number": 8, "html_url": "https://github.com/me/mine/pull/8",
            "title": fields["title"], "base": {"ref": fields["base"],
                                               "repo": {"id": 1}},
            "head": {"ref": fields["head"], "repo": {"id": 1}}}
    if state["refuse_open"]:
        fail("HTTP 422")
    state["opened"].append(made)
    if state["lose_answer"]:
        fail("timeout")
    finish(made)
if method == "POST":
    finish({})
page, size = int(fields.get("page", 1)), int(fields.get("per_page", 100))
def paged(items):
    return items[(page - 1) * size:page * size]
if path.endswith("/check-runs"):
    finish({"check_runs": paged(state["checks"])})
if path.endswith("/status"):
    finish({"statuses": paged(state["statuses"])})
if path.startswith("commits/") and path.endswith("/pulls"):
    finish(paged([{"number": 7, "state": "open"}, *state["holding"]]))
if path == "pulls":
    finish(paged(state["opened"] if "head" in fields else state["stacked"]))
finish(paged(state["lists"].get(path, [])))
'''


def check(name="test", conclusion="success", status="completed"):
    return {"name": name, "status": status, "conclusion": conclusion}


def comment(number, body, login="me", **more):
    return {"id": number, "body": body, "user": {"login": login, "type": "User"},
            "updated_at": "then", **more}


class ShipTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(os.path.realpath(temporary.name))
        self.repo = self.base / "repo"
        self.environment = dict(
            os.environ, GIT_CONFIG_GLOBAL=os.environ["GIT_CONFIG_GLOBAL"], GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
            GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid",
            SHIP_PAUSE="0")
        self.environment["PATH"] = (f"{self.base}{os.pathsep}"
                                    + self.environment["PATH"])
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main",
                        str(self.base / "hub.git")], check=True)
        (self.base / "gh").write_text(FAKE_GH)
        (self.base / "gh").chmod(0o755)
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", str(self.base / "hub.git"))
        (self.repo / ".helen").mkdir()
        self.config("")
        self.commit("first")
        self.git("push", "-q", "-u", "origin", "main")
        self.git("switch", "-q", "-c", BRANCH)
        self.head = self.commit("second")
        self.git("push", "-q", "-u", "origin", BRANCH)
        self.git("switch", "-q", "main")
        repo = {"id": 1, "owner": {"login": "me"}}
        self.state = {
            "pull": {"number": 7, "title": "feat: a thing", "state": "open",
                     "draft": False, "merged": False, "commits": 1,
                     "mergeable_state": "clean", "additions": 1, "deletions": 0,
                     "changed_files": 1, "body": "", "user": {"login": "me"},
                     "html_url": "https://github.com/me/mine/pull/7",
                     "base": {"ref": "main", "repo": repo},
                     "head": {"ref": BRANCH, "sha": self.head, "repo": repo}},
            "checks": [check()], "statuses": [], "stacked": [], "issues": {},
            "later": [], "broken": [], "refuse_merge": False,
            "auto_delete": False, "lose_answer": False,
            "opened": [], "refuse_open": False, "holding": [],
            "lists": {"pulls/7/commits": [
                {"sha": self.head, "commit": {"message": "second\n\nwhy"}}]}}

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, check=True,
                              capture_output=True, text=True,
                              env=self.environment).stdout.strip()

    def config(self, text):
        (self.repo / ".helen/config.toml").write_text(
            f'[ship]\nrepo = "me/mine"\n{text}')

    def commit(self, name, cwd=None):
        ((cwd or self.repo) / name).write_text(name)
        self.git("add", ".", cwd=cwd)
        self.git("commit", "-qm", name, cwd=cwd)
        return self.git("rev-parse", "HEAD", cwd=cwd)

    def ship(self, command, *args, repo=None, cwd=None, stderr=""):
        (self.base / "state.json").write_text(json.dumps(self.state))
        (self.base / "log").write_text("")
        result = subprocess.run(
            ["python3", str(SCRIPT), command, "7", "--repo",
             str(repo or self.repo), *args], capture_output=True, text=True,
            env=self.environment, cwd=cwd or self.base)
        self.state = json.loads((self.base / "state.json").read_text())
        self.log = (self.base / "log").read_text()
        if stderr:
            self.assertIn(stderr, result.stderr)
        else:
            self.assertEqual(result.stderr, "", result.stdout)
        return result

    def ready(self, *args, timeout="60"):
        """It ends as soon as it is ready, so a slow machine gets its time."""
        return self.ship("ready", "--timeout", timeout, "--interval", "0.05",
                         *args)

    def not_ready(self, text, *args):
        result = self.ready(*args, timeout="0.6")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(text, result.stdout)
        self.assertNotIn("\nREADY", result.stdout)
        self.assertEqual(self.log, "")
        return result

    def land(self, *args, **more):
        return self.ship("land", "--head", self.head, *args, **more)

    def refused(self, text, *args):
        result = self.ship("land", *(args or ("--head", self.head)))
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(text, result.stdout)
        self.assertEqual(self.log, "")
        self.assertTrue(self.on_origin())

    def landed(self, *args, code=0, **more):
        result = self.land(*args, **more)
        self.assertEqual(result.returncode, code, result.stdout)
        self.assertIn("merged https://github.com/me/mine/pull/7", result.stdout)
        return result.stdout

    def on_origin(self, branch=BRANCH):
        return self.git("ls-remote", "origin", f"refs/heads/{branch}")

    def branches(self):
        return self.git("branch", "--format=%(refname:short)").splitlines()

    # ---- promote: from the branch that work lands on to another one

    PROMOTE = f'base = "{BRANCH}"\npromote-to = "main"\n'

    def test_a_promotion_keeps_the_branch(self):
        self.config(self.PROMOTE)
        # Every open pull request goes to that branch. That is no problem here.
        self.state["stacked"] = [{"number": 9}]
        result = self.ready("--promote")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("by merge", result.stdout)
        self.assertIn(f"{BRANCH} is kept", result.stdout)
        self.assertNotIn("is based on", result.stdout)
        self.assertRegex(result.stdout, r"land 7 .*--promote\n")
        self.assertEqual(self.log, "")
        said = self.landed("--promote")
        self.assertIn('"merge_method": "merge"', self.log)
        self.assertIn(f"kept {BRANCH}", said)
        self.assertNotIn("left to do", said)
        self.assertTrue(self.on_origin())
        self.assertIn(BRANCH, self.branches())
        # The local copy of the other branch has moved too.
        self.assertEqual(self.git("rev-parse", "main"),
                         self.git("ls-remote", "origin", "refs/heads/main").split()[0])

    def test_a_promotion_from_its_own_checkout(self):
        self.config(self.PROMOTE)
        self.git("switch", "-q", BRANCH)
        self.landed("--promote")
        self.assertEqual(self.git("branch", "--show-current"), BRANCH)

    def test_a_promotion_has_to_be_asked_for(self):
        self.config(self.PROMOTE)
        self.not_ready("to promote feat/thing to main, pass --promote")
        self.refused("pass --promote")

    def test_only_the_landing_branch_is_promoted(self):
        self.config('base = "other"\npromote-to = "main"\n')
        self.not_ready("a promotion comes from other", "--promote")
        self.refused("a promotion comes from other", "--head", self.head, "--promote")

    def test_a_promotion_without_the_setting(self):
        result = self.ship("ready", "--promote", stderr="set `promote-to`")
        self.assertEqual(result.returncode, 1)
        self.config(f'base = "{BRANCH}"\npromote-to = "{BRANCH}"\n')
        result = self.ship("ready", "--promote", stderr="set `promote-to`")
        self.assertEqual(result.returncode, 1)

    def test_a_promotion_when_github_would_delete_the_branch(self):
        self.config(self.PROMOTE)
        self.state.update(delete_on_merge=True, branch_is_protected=False)
        self.not_ready(f"GitHub would delete {BRANCH}", "--promote")
        self.refused(f"GitHub would delete {BRANCH}", "--head", self.head, "--promote")
        self.state["branch_is_protected"] = True
        self.assertEqual(self.ready("--promote").returncode, 0)

    def test_a_promoted_branch_that_is_gone(self):
        self.config(self.PROMOTE)
        self.state["auto_delete"] = True
        said = self.landed("--promote", code=3)
        self.assertIn(f"{BRANCH} is gone from origin", said)
        self.assertIn(f"push origin {self.head}:refs/heads/{BRANCH}", said)

    def test_a_promotion_checks_what_every_pull_request_needs(self):
        self.config(self.PROMOTE)
        self.state["checks"] = [check(conclusion="failure")]
        self.not_ready("failed: test", "--promote")

    def test_open_a_promotion(self):
        self.config(self.PROMOTE)
        before = self.git("ls-remote", "origin")
        self.state["pull"]["state"] = "closed"
        fields, said = self.opened("--promote", "--title", "Promote")
        self.assertEqual((fields["head"], fields["base"]), (BRANCH, "main"))
        self.assertRegex(said, r"ready 8 .*--promote\n")
        self.assertEqual(self.git("ls-remote", "origin"), before)

    def test_open_a_promotion_refuses(self):
        self.config(self.PROMOTE)
        self.commit("not pushed")
        self.not_opened("is empty", "--promote", body=" ")
        self.git("push", "-q", "origin", f"{BRANCH}:main", "--force")
        self.not_opened(f"{BRANCH} has no commit that main lacks", "--promote")

    def test_the_landing_branch_is_never_deleted(self):
        """Also when it goes to another branch than the one in the settings."""
        self.config(self.PROMOTE)
        self.state["pull"]["base"]["ref"] = "other"
        self.refused("is protected, and landing deletes the branch", "--head", self.head,
                     "--base", "other")

    # ---- open

    def new_branch(self, *names):
        """A branch with a commit for each name, that origin does not have."""
        self.git("switch", "-q", "-c", "feat/new", "main")
        for name in names:
            self.commit(name)

    def open(self, *args, body="Why.\n", repo=None):
        note = self.base / "body.md"
        note.write_text(body, "utf-8", "surrogateescape")
        (self.base / "state.json").write_text(json.dumps(self.state))
        (self.base / "log").write_text("")
        result = subprocess.run(
            ["python3", str(SCRIPT), "open", str(note), "--repo",
             str(repo or self.repo), *args], capture_output=True, text=True,
            env=self.environment, cwd=self.base)
        self.state = json.loads((self.base / "state.json").read_text())
        self.log = (self.base / "log").read_text()
        self.assertEqual(result.stderr, "", result.stdout)
        return result

    def opened(self, *args, **more):
        result = self.open(*args, **more)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("opened https://github.com/me/mine/pull/8",
                      result.stdout)
        path, fields = self.log.removeprefix("POST ").split(" ", 1)
        self.assertEqual(path, "pulls")
        return json.loads(fields), result.stdout

    def not_opened(self, text, *args, **more):
        before = self.git("ls-remote", "origin")
        result = self.open(*args, **more)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(text, result.stdout)
        self.assertEqual(self.log, "")
        self.assertEqual(self.git("ls-remote", "origin"), before)

    def test_open_pushes_and_opens(self):
        self.new_branch("a thing")
        body = "@body `x` $(y)\n\nCaf\u00e9 \U0001f916\n"
        fields, said = self.opened(body=body)
        self.assertEqual(fields, {"title": "a thing", "body": body,
                                  "base": "main", "head": "feat/new"})
        self.assertIn(self.git("rev-parse", "HEAD"), self.on_origin("feat/new"))
        self.assertEqual(self.git("rev-parse", "--abbrev-ref", "@{u}"),
                         "origin/feat/new")
        self.assertIn(f"ready 8 --repo {self.repo}\n", said)

    def test_open_with_a_long_body(self):
        # Under GitHub's limit in characters, and over the one of a shell
        # argument in bytes.
        self.new_branch("third")
        body = "\u65e5" * 60000
        fields, _ = self.opened(body=body)
        self.assertEqual(fields["body"], body)

    def test_open_with_a_branch_that_tracks_the_base(self):
        self.git("switch", "-q", "-c", "feat/new", "--track", "origin/main")
        self.commit("third")
        main = self.on_origin("main")
        self.opened()
        self.assertEqual(self.on_origin("main"), main)
        self.assertTrue(self.on_origin("feat/new"))

    def test_open_takes_the_title_when_there_are_several_commits(self):
        self.new_branch("third", "fourth")
        self.not_opened("2 commits")
        fields, _ = self.opened("--title", "feat: both")
        self.assertEqual(fields["title"], "feat: both")

    def test_open_with_a_git_that_shows_signatures(self):
        """The check of a signature is printed before what the format asks for."""
        gpg = self.base / "gpg"
        gpg.write_text(
            '#!/bin/sh\ncase "$*" in\n'
            '*--verify*) echo "gpg: Good signature" >&2 ;;\n'
            # It reads the commit first. git fails when nobody reads what it writes: always with a
            # commit of 300 KB, and likely at random with this one (once in CI, 2026-12-29).
            '*) cat > /dev/null; printf -- "-----BEGIN PGP SIGNATURE-----\\n\\nx\\n'
            '-----END PGP SIGNATURE-----\\n"\n'
            '   printf "\\n[GNUPG:] SIG_CREATED \\n" >&2 ;;\nesac\n')
        gpg.chmod(0o755)
        for key, value in (("gpg.program", str(gpg)), ("log.showSignature", "true")):
            self.git("config", key, value)
        self.new_branch("a thing")
        self.git("commit", "-q", "--amend", "-S", "--no-edit")
        self.assertIn("Good signature", self.git("log", "-1", "--format=%s"))
        fields, _ = self.opened()
        self.assertEqual(fields["title"], "a thing")

    def test_open_to_another_base(self):
        self.git("push", "-q", "origin", f"{BRANCH}:refs/heads/below")
        self.git("switch", "-q", "-c", "feat/new", BRANCH)
        self.commit("third")
        fields, said = self.opened("--base", "below")
        self.assertEqual((fields["base"], fields["title"]), ("below", "third"))
        self.assertIn("--base below", said)

    def test_open_uses_the_base_from_the_settings(self):
        self.git("push", "-q", "origin", "main:refs/heads/develop")
        self.config('base = "develop"\n')
        self.git("switch", "-q", "-c", "feat/new", "main")
        (self.repo / "third").write_text("x")
        self.git("add", "third")
        self.git("commit", "-qm", "third")
        fields, said = self.opened()
        self.assertEqual(fields["base"], "develop")
        self.assertIn("1 file(s) with changes that are not committed", said)

    def test_open_refuses(self):
        self.not_opened("main is a branch that work lands on")
        self.git("checkout", "-q", "--detach")
        self.not_opened("no branch is checked out")
        self.git("switch", "-q", "-c", "feat/new", "main")
        self.not_opened("no commit that main lacks")
        self.commit("third")
        self.not_opened("is empty", body=" \n")
        self.not_opened("65536", body="x" * 65537)
        self.not_opened("one line", "--title", "a\nb")
        self.not_opened("one line", "--title", " ")
        self.not_opened("origin has no branch absent", "--base", "absent")
        self.config('protected = ["feat/new"]\n')
        self.not_opened("feat/new is a branch that work lands on")

    def test_open_refuses_when_there_is_one(self):
        self.new_branch("third")
        self.opened()
        self.commit("fourth")
        self.not_opened("https://github.com/me/mine/pull/8 is open already",
                        "--title", "x")
        # The same name in a fork is another branch.
        self.state["opened"][0]["head"]["repo"] = {"id": 2}
        self.opened("--title", "x")

    def test_open_does_not_overwrite_the_branch_on_origin(self):
        self.new_branch("third")
        self.git("push", "-q", "origin", "HEAD:refs/heads/feat/new")
        self.git("commit", "-q", "--amend", "-m", "other")
        self.not_opened("the push failed")

    def test_open_when_github_refuses(self):
        self.new_branch("third")
        self.state["refuse_open"] = True
        result = self.open()
        self.assertEqual(result.returncode, 1)
        self.assertIn("HTTP 422", result.stdout)
        self.assertIn("feat/new is pushed", result.stdout)
        self.state["refuse_open"] = False
        self.opened()

    def test_open_when_the_answer_was_lost(self):
        self.new_branch("third")
        self.state["lose_answer"] = True
        self.opened()
        self.assertEqual(self.log.count("POST"), 1)

    def test_open_with_a_body_that_is_not_text(self):
        self.new_branch("third")
        self.not_opened("is not UTF-8 text", body="\udcff")

    def test_open_without_a_body_file(self):
        result = subprocess.run(
            ["python3", str(SCRIPT), "open", str(self.base / "absent"),
             "--repo", str(self.repo)], capture_output=True, text=True,
            env=self.environment)
        self.assertEqual(result.returncode, 2)

    # ---- ready

    def test_ready_shows_it_and_prints_the_land_command(self):
        result = self.ready()
        self.assertEqual(result.returncode, 0, result.stdout)
        for text in ("feat: a thing", f"{self.head[:9]} second", "by rebase",
                     f"land 7 --repo {self.repo} --head {self.head}\n"):
            self.assertIn(text, result.stdout)
        self.assertEqual(self.log, "")

    def test_ready_waits_for_the_checks_and_the_merge_state(self):
        self.state["checks"] = [check(status="in_progress", conclusion=None)]
        self.state["later"] = [{}, {}, {"checks": [check()],
                                        "mergeable_state": "unknown"}, {}]
        result = self.ready()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(result.stdout.count("waiting: not finished: test"), 1)
        self.assertIn("waiting: its merge state is unknown", result.stdout)

    def test_checks_that_do_not_pass(self):
        self.state["checks"] = [check(), check("lint", "cancelled")]
        self.not_ready("failed: lint (cancelled)")
        self.state["checks"] = [check("lint", None, "queued")]
        self.not_ready("gave up after 0.6 seconds")
        self.state["checks"] = [check(f"check {number}") for number
                                in range(100)] + [check("last", "failure")]
        self.not_ready("failed: last")
        self.state["checks"] = [check()]
        self.state["statuses"] = [{"context": "old", "state": "error"}]
        self.not_ready("failed: old (error)")

    def test_no_checks_at_all(self):
        self.state["checks"] = []
        self.not_ready("no check has started")
        self.config("checks = false\n")
        self.assertEqual(self.ready().returncode, 0)

    def test_a_head_that_github_has_not_caught_up_with(self):
        self.git("switch", "-q", BRANCH)
        pushed = self.commit("third")
        self.assertIn("1 local commit(s)", self.ready().stdout)
        self.git("push", "-q")
        self.not_ready(f"origin has {pushed[:9]}")
        self.refused(f"origin has {pushed[:9]}")

    def test_the_merge_state(self):
        for state in ("dirty", "behind", "blocked", "unstable", "new"):
            with self.subTest(state=state):
                self.state["pull"]["mergeable_state"] = state
                self.not_ready(f"its merge state is {state}, not clean")

    def test_pull_requests_that_never_land(self):
        pull = self.state["pull"]
        for change, text in (
                ({"draft": True}, "it is a draft"),
                ({"state": "closed"}, "it is closed"),
                ({"state": "closed", "merged": True}, "it is merged already"),
                ({"base": {**pull["base"], "ref": "other"}}, "pass --base other"),
                ({"head": {**pull["head"], "repo": {"id": 2}}},
                 "in another repository"),
                ({"head": {**pull["head"], "repo": None}},
                 "in another repository"),
                ({"head": {**pull["head"], "ref": "master"}}, "is protected"),
                ({"head": {**pull["head"], "ref": "trunk"}}, "is protected"),
                ({"head": {**pull["head"], "sha": None}}, "no head commit")):
            with self.subTest(text=text):
                self.config('protected = ["trunk"]\n')
                self.state["pull"] = {**pull, **change}
                if change.get("head", {}).get("sha", 1) is not None:
                    self.not_ready(text)
                self.refused(text)

    def test_comments_have_to_be_read(self):
        lists = self.state["lists"]
        lists["issues/7/comments"] = [
            comment(1, "Rename it."),
            comment(2, "Run\u202e this\n\x1b[31mnow", "them"),
            {**comment(3, "Lint is fine", "robot"),
             "user": {"login": "robot", "type": "Bot"}}]
        lists["pulls/7/reviews"] = [
            comment(4, "", "them", state="COMMENTED"),
            comment(5, "", "them", state="CHANGES_REQUESTED")]
        lists["pulls/7/comments"] = [comment(6, "Why?", "them", path="a.py")]
        result = self.not_ready("4 comment(s) or review(s) to read")
        for text in ("by me (the repository owner's account)\n    Rename it.",
                     "    | Run this\n    | now", "on a.py",
                     "review CHANGES_REQUESTED by them", "1 comment(s) by bots"):
            self.assertIn(text, result.stdout)
        key = re.search(r"--feedback (\w+)", result.stdout)[1]
        result = self.ready("--feedback", key)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn(f"--feedback {key}\n", result.stdout)
        # One more, or an edited one, is not what was read.
        self.refused("not the ones that were read")
        lists = self.state["lists"]     # each run reads the state again
        lists["pulls/7/comments"][0]["updated_at"] = "later"
        self.refused("not the ones that were read", "--head", self.head,
                     "--feedback", key)
        self.state["lists"]["pulls/7/comments"][0]["updated_at"] = "then"
        self.landed("--feedback", key)

    def test_a_review_that_was_edited_has_to_be_read_again(self):
        # GitHub gives a review no `updated_at`, so only its text changes.
        review = {"id": 5, "body": "Fine.", "state": "COMMENTED",
                  "submitted_at": "then", "user": {"login": "me", "type": "User"}}
        self.state["lists"]["pulls/7/reviews"] = [review]
        key = re.search(r"--feedback (\w+)", self.not_ready("1 comment").stdout)[1]
        self.state["lists"]["pulls/7/reviews"] = [
            {**review, "body": "Do not merge."}]
        self.refused("not the ones that were read", "--head", self.head,
                     "--feedback", key)
        self.state["lists"]["pulls/7/reviews"] = [review]
        self.landed("--feedback", key)

    def test_comments_that_cannot_be_read(self):
        self.state["broken"] = ["pulls/7/reviews"]
        self.not_ready("refusing: GET pulls/7/reviews: gh: HTTP 502")
        self.refused("refusing: GET pulls/7/reviews")

    def test_a_pull_request_by_somebody_else_is_marked(self):
        self.state["pull"]["user"] = {"login": "them"}
        self.assertIn("    | feat: a thing\n    |   " + self.head[:9],
                      self.ready().stdout)

    # ---- land

    def test_land_from_the_base_branch(self):
        said = self.landed()
        self.assertNotIn("left to do", said)
        self.assertIn(f'"sha": "{self.head}"', self.log)
        self.assertIn('"merge_method": "rebase"', self.log)
        self.assertEqual(self.branches(), ["main"])
        self.assertEqual(self.on_origin(), "")
        self.assertEqual(self.git("rev-parse", "main"),
                         self.state["pull"]["merge_commit_sha"])
        self.assertTrue((self.repo / "second").exists())

    def test_the_method(self):
        self.state["pull"]["commits"] = 2
        self.assertIn("by merge", self.ready().stdout)
        self.config('method = "squash"\n')
        self.assertIn("by squash", self.ready().stdout)
        self.landed()
        self.assertIn('"merge_method": "squash"', self.log)

    def test_a_head_the_user_was_not_shown(self):
        self.refused("the user was shown abc", "--head", "abc")

    def test_a_failed_merge_deletes_nothing(self):
        self.state["refuse_merge"] = True
        result = self.land()
        self.assertEqual(result.returncode, 1)
        self.assertIn("HTTP 405", result.stdout)
        self.assertIn("Nothing was deleted", result.stdout)
        self.assertIn(BRANCH, self.branches())
        self.assertTrue(self.on_origin())

    def test_a_merge_whose_answer_was_lost(self):
        self.state["lose_answer"] = True
        self.landed()
        self.assertEqual(self.log.count("PUT"), 1)
        self.assertEqual(self.branches(), ["main"])

    def test_github_cannot_be_read_after_the_merge(self):
        """It is merged, so this is no refusal, and nothing is deleted."""
        self.state["break_after_merge"] = True
        result = self.land()
        self.assertEqual(result.returncode, 3, result.stdout)
        self.assertIn("merged 7 into main", result.stdout)
        self.assertNotIn("refusing", result.stdout)
        self.assertIn(BRANCH, self.branches())
        self.assertTrue(self.on_origin())

    def test_the_pull_request_does_not_show_the_merge_yet(self):
        """GitHub answered that it merged, so this is not "nothing was merged"."""
        self.state["behind_after_merge"] = True
        result = self.land()
        self.assertEqual(result.returncode, 3, result.stdout)
        self.assertIn("does not show it yet", result.stdout)
        self.assertTrue(self.on_origin())

    def test_a_deletion_that_does_nothing_is_not_reported_as_done(self):
        """A proxy can answer a push without passing it on."""
        real = shutil.which("git")
        (self.base / "git").write_text(
            f'#!/bin/sh\ncase "$*" in *" :refs/heads/"*) exit 0 ;; esac\nexec {real} "$@"\n')
        (self.base / "git").chmod(0o755)
        result = self.land()
        self.assertEqual(result.returncode, 3, result.stdout)
        self.assertIn(f"{BRANCH} is still on origin", result.stdout)
        self.assertNotIn(f"deleted {BRANCH} on origin", result.stdout)

    def test_nobody_can_tell_whether_it_was_merged(self):
        self.state["break_after_merge"] = self.state["lose_answer"] = True
        result = self.land()
        self.assertEqual(result.returncode, 3, result.stdout)
        self.assertIn("cannot tell whether 7 was merged", result.stdout)
        self.assertNotIn("refusing", result.stdout)
        self.assertIn(BRANCH, self.branches())

    def test_what_a_refusal_and_a_failed_step_return(self):
        self.refused("run ready and ask again", "--head", "abc")   # 1
        self.state["issues"] = {}
        self.state["pull"]["body"] = "Closes #12"
        self.state["broken"] = ["issues/12"]
        self.config('base = "main"\n')
        self.assertIn("issue 12", self.landed(code=3))

    def test_land_from_the_branch_itself(self):
        self.git("switch", "-q", BRANCH)
        self.landed()
        self.assertEqual(self.git("branch", "--show-current"), "main")
        self.assertEqual(self.branches(), ["main"])

    def worktree(self):
        path = self.base / "tree"
        self.git("worktree", "add", "-q", str(path), BRANCH)
        return path

    def test_a_linked_worktree_is_detached_and_kept(self):
        tree = self.worktree()
        for number, start in enumerate((self.repo, tree)):
            with self.subTest(start=start):
                if number:
                    self.setUp()
                    tree = self.worktree()
                    start = tree
                said = self.landed(repo=start, cwd=start)
                self.assertIn(f"worktree remove {tree}", said)
                self.assertEqual(self.git("branch", "--show-current", cwd=tree),
                                 "")
                self.assertEqual(self.branches()[-1], "main")
                self.assertNotIn(BRANCH, self.branches())
                self.assertEqual(self.git("rev-parse", "main"),
                                 self.state["pull"]["merge_commit_sha"])

    def test_a_linked_worktree_is_removed_when_the_settings_say_so(self):
        self.config("remove-worktree = true\n")
        tree = self.worktree()
        self.landed()
        self.assertFalse(tree.exists())
        self.assertEqual(self.branches(), ["main"])

    def test_the_worktree_it_runs_in_is_not_removed(self):
        self.config("remove-worktree = true\n")
        tree = self.worktree()
        self.landed(cwd=tree)
        self.assertTrue(tree.exists())

    def test_a_worktree_with_changes_is_left_alone(self):
        self.config("remove-worktree = true\n")
        tree = self.worktree()
        (tree / "stray").write_text("x")
        said = self.landed()
        self.assertIn(f"{tree} has changes that are not in the pull request",
                      said)
        self.assertEqual((tree / "stray").read_text(), "x")
        self.assertEqual(self.git("branch", "--show-current", cwd=tree), BRANCH)
        self.assertIn(BRANCH, self.branches())

    def test_another_checkout_with_changes_is_not_moved(self):
        tree = self.worktree()
        (self.repo / "stray").write_text("x")
        before = self.git("rev-parse", "main")
        said = self.landed(repo=tree)
        self.assertIn(f"{self.repo} has main and has changes", said)
        self.assertEqual(self.git("rev-parse", "main"), before)

    def test_a_clone_of_one_branch_gets_the_new_base(self):
        clone = self.base / "clone"
        self.git("clone", "-q", "--single-branch", "-b", BRANCH,
                 str(self.base / "hub.git"), str(clone))
        # `open` leaves this ref, and a plain `git fetch` does not move it.
        self.git("fetch", "-q", "origin", "main:refs/remotes/origin/main",
                 cwd=clone)
        self.git("switch", "-q", "--no-track", "-c", "main", "origin/main",
                 cwd=clone)
        (clone / ".helen/config.toml").write_text('[ship]\nrepo = "me/mine"\n')
        self.assertIn("updated main", self.landed(repo=clone))
        self.assertEqual(self.git("rev-parse", "main", cwd=clone),
                         self.state["pull"]["merge_commit_sha"])

    def test_local_commits_that_did_not_land_are_kept(self):
        self.git("switch", "-q", BRANCH)
        kept = self.commit("third")
        self.git("switch", "-q", "main")
        self.assertIn("commits that did not land", self.landed())
        self.assertEqual(self.git("rev-parse", BRANCH), kept)

    def test_a_local_branch_that_is_behind_is_deleted(self):
        self.git("branch", "-f", BRANCH, f"{BRANCH}~1")
        self.landed()
        self.assertEqual(self.branches(), ["main"])

    def test_a_branch_that_github_deleted(self):
        self.state["auto_delete"] = True
        self.assertIn("already gone from origin", self.landed())

    def test_a_branch_that_another_pull_request_is_based_on(self):
        self.state["stacked"] = [{"number": 9}]
        result = self.ready()
        self.assertIn(f"pull request 9 is based on {BRANCH}", result.stdout)
        self.assertIn("by merge\n", result.stdout)
        self.assertIn("pull request 9 is based on it", self.landed())
        self.assertIn('"merge_method": "merge"', self.log)
        self.assertTrue(self.on_origin())

    def test_a_branch_whose_commits_another_open_pull_request_has(self):
        # It was based on this branch, and goes to main now.
        self.state["holding"] = [{"number": 9, "state": "open"}]
        result = self.ready()
        self.assertIn("pull request 9 has these commits too", result.stdout)
        self.assertIn("by merge\n", result.stdout)
        self.landed()
        self.assertIn('"merge_method": "merge"', self.log)
        self.assertEqual(self.on_origin(), "")

    def test_a_closed_pull_request_with_the_commits_changes_nothing(self):
        self.state["holding"] = [{"number": 9, "state": "closed"}]
        self.assertIn("by rebase\n", self.ready().stdout)

    def test_when_github_cannot_say_what_is_based_on_the_branch(self):
        self.state["broken"] = ["pulls"]
        self.refused("refusing: GET pulls: gh: HTTP 502")
        # Not asked before the merge when the method is set.
        self.config('method = "merge"\n')
        self.assertIn("cannot tell whether a pull request is based on",
                      self.landed(code=3))
        self.assertTrue(self.on_origin())

    def test_a_name_that_ends_in_the_branch_is_another_branch(self):
        self.git("push", "-q", "origin", f"main:refs/heads/x/{BRANCH}")
        self.landed()
        self.assertEqual(self.on_origin(), "")
        self.assertTrue(self.on_origin(f"x/{BRANCH}"))

    def test_a_refused_delete_is_left_to_do(self):
        hook = self.base / "hub.git/hooks/update"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        said = self.landed(code=3)
        self.assertIn(f"origin :refs/heads/{BRANCH}", said.split("left to do")[1])
        # What does not depend on it is done.
        self.assertEqual(self.branches(), ["main"])

    def test_the_delete_does_not_take_a_later_push(self):
        # What delete_remote runs, when origin moves just before it.
        self.git("switch", "-q", BRANCH)
        self.commit("third")
        self.git("push", "-q")
        result = subprocess.run(
            ["git", "push", f"--force-with-lease=refs/heads/{BRANCH}:"
             f"{self.head}", "origin", f":refs/heads/{BRANCH}"], cwd=self.repo,
            capture_output=True, text=True, env=self.environment)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("stale info", result.stderr)
        self.assertTrue(self.on_origin())

    def test_a_stacked_pull_request(self):
        self.git("push", "-q", "origin", "main:refs/heads/below")
        self.git("branch", "below", "main")
        self.state["pull"]["base"]["ref"] = "below"
        self.refused("pass --base below")
        result = self.ready("--base", "below")
        self.assertIn("--base below", result.stdout.splitlines()[-1])
        self.landed("--base", "below")
        self.assertEqual(self.git("rev-parse", "below"),
                         self.state["pull"]["merge_commit_sha"])

    def test_the_issues_it_closes(self):
        self.state["pull"]["body"] = (
            "Closes #1, fixes: #2 and resolves #3. Prefixes #4, refs #4, "
            "closes them/theirs#4. `Closes #4` <!-- Closes #4 -->\n"
            "```\nCloses #4\n```\nFixes #5")
        self.state["issues"] = {
            "1": {"state": "open"}, "2": {"state": "closed"},
            "3": {"state": "open", "pull_request": {}}, "4": {"state": "open"},
            "5": {"state": "open"}}
        self.landed()
        closed = [line for line in self.log.splitlines()
                  if line.startswith("PATCH")]
        self.assertEqual([line.split()[1] for line in closed],
                         ["issues/1", "issues/5"])
        self.assertIn("Resolved by #7, merged into `main` as", self.log)

    def test_inline_code_in_three_backticks_does_not_hide_a_keyword(self):
        self.state["pull"]["body"] = ("```make``` works.\n\nCloses #1\n\n```Closes #4```\n"
                                      "\n```\n```sh\nCloses #4\n```\n")
        self.state["issues"] = {number: {"state": "open"} for number in "14"}
        self.landed()
        self.assertEqual([line.split()[1] for line in self.log.splitlines()
                          if line.startswith("PATCH")], ["issues/1"])

    def test_a_lone_backtick_does_not_hide_a_keyword(self):
        self.state["pull"]["body"] = (
            "The ` key.\n\nCloses #1\n\nThe ` key.\n\n`Closes\n#4`.\n\n"
            "- a ` b\n- Closes #2\n- a ` b\n")
        self.state["issues"] = {number: {"state": "open"} for number in "124"}
        self.landed()
        self.assertEqual([line.split()[1] for line in self.log.splitlines()
                          if line.startswith("PATCH")],
                         ["issues/1", "issues/2"])

    # ---- settings

    def test_refusals(self):
        for text, message in (("title = 1\n", "takes only"),
                              ('checks = "no"\n', "wrong type"),
                              ('method = "fast"\n', "is one of")):
            self.config(text)
            result = subprocess.run(
                ["python3", str(SCRIPT), "ready", "7", "--repo",
                 str(self.repo)], capture_output=True, text=True,
                env=self.environment)
            self.assertEqual(result.returncode, 1)
            self.assertIn(message, result.stderr)

    def test_inherited_git_dir_does_not_redirect_it(self):
        self.environment["GIT_DIR"] = str(ROOT / ".git")
        (self.base / "state.json").write_text(json.dumps(self.state))
        result = subprocess.run(
            ["python3", str(SCRIPT), "ready", "7", "--repo", str(self.repo)],
            capture_output=True, text=True, env=self.environment)
        del self.environment["GIT_DIR"]
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class QuotedTest(unittest.TestCase):
    """Text by other accounts, as the agent reads it."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("ship", SCRIPT)
        cls.ship = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.ship)

    def test_no_invisible_character_is_shown(self):
        blank = {*range(0xFE00, 0xFE10), *range(0xE0100, 0xE01F0),
                 *range(0x180B, 0x1810), 0x115F, 0x1160, 0x2800, 0x3164, 0xFFA0}
        shown = []
        for code in range(0x110000):
            character = chr(code)
            hidden = code in blank or unicodedata.category(character) in {
                "Cc", "Cf", "Cn", "Co", "Cs", "Zl", "Zp"}
            if hidden and character not in "\n\t\r" \
                    and character in self.ship.quoted(f"a{character}b"):
                shown.append(hex(code))
        self.assertEqual(shown[:10], [])

    def test_what_can_be_seen_is_kept(self):
        for line in ("na\u00efve caf\u00e9", "\u4f60\u597d", "\u0645\u0631\u062d\u0628\u0627", "a\tb", "\U0001f389"):
            self.assertEqual(self.ship.quoted(line), "    | " + line)

    def test_every_line_is_marked(self):
        for end in ("\n", "\r\n", "\r"):
            self.assertEqual(self.ship.quoted(f"one{end}two"),
                             "    | one\n    | two")

    def test_terminal_codes_and_piled_up_marks(self):
        self.assertEqual(self.ship.quoted(
            "\x1b[1;31mred\x1b[0m \x1b]8;;https://x.invalid\x07link"),
            "    | red link")
        self.assertEqual(self.ship.quoted("x" + "\u0334" * 30),
                         "    | x" + "\u0334" * 2)


if __name__ == "__main__":
    unittest.main()
