"""wiki-concepts' concepts.py, with a stand-in for claude."""
import datetime
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / ".agents/skills/wiki-concepts/scripts/concepts.py"
TODAY = datetime.date.today()
NEW = (TODAY - datetime.timedelta(days=1)).isoformat()
OLD = (TODAY - datetime.timedelta(days=40)).isoformat()
# Says which login it has, answers from files in turn, and logs each call.
FAKE_CLAUDE = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
here = Path(__file__).parent
with (here / "calls").open("a") as log:
    log.write(json.dumps({"argv": sys.argv[1:], "env": sorted(os.environ),
                          "cwd": os.listdir("."),
                          "text": "" if "auth" in sys.argv
                                  else sys.stdin.read()}) + "\\n")
if "auth" in sys.argv:
    print((here / "login").read_text())
    sys.exit()
answers = json.loads((here / "answers").read_text())
print(json.dumps(answers.pop(0)))
(here / "answers").write_text(json.dumps(answers))
"""


def load():
    spec = importlib.util.spec_from_file_location("concepts", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


concepts = load()


def entry(term, introduced, checked=None, anchor="alpha", where="`src.txt`"):
    return (f"### {term}\n_Introduced: {introduced} · Checked: "
            f"{checked or introduced}_\n\nA thing the repo does.\n\n"
            f"Where: {where}\nAnchor: `{anchor}`\n")


def page(title, entries, swept=None):
    line = f"_Last swept for new concepts: {swept}_\n\n" if swept else ""
    return (f"# {title}\n\n_Last modified: 2026-01-01_\n\nIntro.\n\n{line}"
            "## Entries\n\n" + "\n".join(entries))


class Fixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(os.path.realpath(temporary.name))
        self.bin = self.base / "bin"
        self.bin.mkdir()
        (self.bin / "claude").write_text(FAKE_CLAUDE)
        (self.bin / "claude").chmod(0o755)
        self.repo = self.base / "repo"
        (self.repo / "wiki/concepts").mkdir(parents=True)
        self.recent = self.repo / "wiki/concepts/recent.md"
        self.glossary = self.repo / "wiki/concepts/glossary.md"
        (self.repo / "src.txt").write_text("one\ntwo alpha three\nfour\n")
        self.environment = {name: value for name, value in os.environ.items()
                            if name not in concepts.CI_ENV}
        self.environment.update(
            PATH=f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            GIT_CONFIG_GLOBAL=os.environ["GIT_CONFIG_GLOBAL"], GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
            GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
        self.git("init", "-q")
        self.login("claude.ai")
        self.answers()
        self.write([entry("Beta", OLD), entry("Alpha", OLD)], [])

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True,
                       capture_output=True, env=self.environment)

    def login(self, method, provider="firstParty", logged_in=True):
        (self.bin / "login").write_text(json.dumps(
            {"loggedIn": logged_in, "authMethod": method,
             "apiProvider": provider, "email": "someone@example.invalid"}))

    def answers(self, *texts, **more):
        (self.bin / "answers").write_text(json.dumps(
            [{"result": text, **more} for text in texts]))

    def write(self, recent, glossary, swept=NEW):
        self.recent.write_text(page("Recent", recent, swept))
        self.glossary.write_text(page("Glossary", glossary))

    def config(self, text):
        (self.repo / ".helen").mkdir(exist_ok=True)
        (self.repo / ".helen/config.toml").write_text(f"[wiki-concepts]\n{text}")

    def run_(self, *args, **env):
        return subprocess.run(
            ["python3", str(SCRIPT), *args[:1], "--repo",
             str(self.repo / "wiki"), *args[1:]], capture_output=True, text=True,
            env={**self.environment, **env}, cwd=self.base)

    def ok(self, *args, **env):
        result = self.run_(*args, **env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def calls(self, model_only=True):
        path = self.bin / "calls"
        found = [json.loads(line) for line in path.read_text().splitlines()] \
            if path.exists() else []
        return [call for call in found
                if not model_only or "auth" not in call["argv"]]

    def refused(self, text, *args, **env):
        result = self.run_(*args, **env)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn(text, result.stderr)
        self.assertNotIn("example.invalid", result.stdout + result.stderr)
        self.assertEqual(self.calls(), [])


class RouteTest(Fixture):
    def test_no_route_calls_nothing_and_says_to_ask(self):
        for command in ("review", "suggest"):
            self.refused("Ask the user which one", command)
        self.assertEqual(self.calls(model_only=False), [])

    def test_only_one_route(self):
        self.refused("not allowed with", "review", "--direct", "--prompt")

    def test_direct(self):
        self.answers("KEEP Beta\nKEEP Alpha",
                     "REWORD beta: timing differs\nKEEP Alpha",
                     "KEEP Beta\nKEEP Alpha")
        said = self.ok("review", "--direct", ANTHROPIC_API_KEY="x",
                       ANTHROPIC_BASE_URL="https://example.invalid",
                       CLAUDE_CODE_USE_BEDROCK="1")
        self.assertIn("calling haiku 3 time(s) with the login claude.ai\n", said)
        self.assertIn("FLAGGED Beta (1/3 runs)\n  REWORD: timing differs\n", said)
        self.assertIn("KEEP in every run: Alpha", said)
        self.assertEqual(len(self.calls()), 3)
        for call in self.calls(model_only=False):
            for name in concepts.BILLING_ENV:
                self.assertNotIn(name, call["env"])
        call = self.calls()[0]
        for option in ("--tools", "--setting-sources"):
            self.assertEqual(call["argv"][call["argv"].index(option) + 1], "")
        self.assertIn("--strict-mcp-config", call["argv"])
        self.assertEqual(call["cwd"], [])
        self.assertIn("two alpha three", call["text"])

    def test_the_two_routes_ask_and_report_the_same(self):
        answers = ["KEEP Beta\nSTALE Alpha: gone", "KEEP Beta\nKEEP Alpha"]
        self.answers(*answers)
        direct = self.ok("review", "--runs", "2", "--direct")
        prompt = self.ok("review", "--runs", "2", "--prompt")
        call = self.calls()[0]
        system = call["argv"][call["argv"].index("--system-prompt") + 1]
        self.assertEqual(prompt, f"{system}\n\n{call['text']}\n")
        self.assertEqual(len(self.calls()), 2)      # --prompt called nothing
        files = []
        for number, text in enumerate(answers):
            files.append(str(self.base / f"answer{number}"))
            Path(files[-1]).write_text(text)
        report = self.ok("review", "--runs", "2", "--replies", *files)
        self.assertEqual(direct.split("\n", 1)[1], report)
        self.assertEqual(len(self.calls()), 2)

    def test_an_entry_that_a_run_skipped(self):
        (self.base / "one").write_text("KEEP Beta\nchatter")
        said = self.ok("review", "--replies", str(self.base / "one"))
        self.assertIn("note: 1 answer(s), where 3 are usual", said)
        self.assertIn("UNANSWERED Alpha (verdict in 0/1 runs)", said)

    def test_two_verdicts_of_one_run_count_as_one(self):
        files = []
        for number, text in enumerate((
                "KEEP Beta\nKEEP Beta\nKEEP Alpha\nREWORD Alpha: one\n"
                "REWORD Alpha: two", "KEEP Beta... ", "KEEP Beta\nKEEP Alpha")):
            files.append(str(self.base / f"answer{number}"))
            Path(files[-1]).write_text(text)
        said = self.ok("review", "--replies", *files)
        self.assertIn("UNANSWERED Beta (verdict in 2/3 runs)", said)
        self.assertIn("FLAGGED Alpha (1/3 runs)\n  REWORD: one\n  REWORD: two",
                      said)

    def test_nothing_due_calls_nothing(self):
        self.write([entry("Beta", NEW)], [])
        self.assertIn("no entries checked 30+ days ago",
                      self.ok("review", "--direct"))
        self.assertEqual(self.calls(model_only=False), [])
        self.answers("KEEP Beta")
        self.ok("review", "--direct", "--all", "--runs", "1")
        self.assertEqual(len(self.calls()), 1)

    def test_ci_never_calls_a_model(self):
        for name in ("CI", "GITHUB_ACTIONS"):
            for command in ("review", "suggest"):
                self.refused("no model is called in CI", command, "--direct",
                             "--oauth-token", **{name: "true"})
        self.assertEqual(self.calls(model_only=False), [])
        self.answers("KEEP Beta\nKEEP Alpha")
        self.ok("review", "--direct", "--runs", "1", CI="false")

    def test_logins(self):
        for login in (("api_key",), ("claude.ai", "bedrock"),
                      ("claude.ai", "firstParty", False),
                      ("oauth_token", "vertex"), (None,)):
            self.login(*login)
            self.refused("not a subscription login", "review", "--direct",
                         "--oauth-token")
        (self.bin / "login").write_text("no")
        self.refused("printed no JSON", "review", "--direct")

    def test_a_token_needs_its_own_yes(self):
        self.login("oauth_token")
        self.refused("on a yes pass --oauth-token", "review", "--direct")
        self.answers("KEEP Beta\nKEEP Alpha")
        self.assertIn("with the login oauth_token", self.ok(
            "review", "--direct", "--runs", "1", "--oauth-token"))

    def test_a_model_that_does_not_answer(self):
        self.answers("overloaded", is_error=True)
        result = self.run_("review", "--direct")
        self.assertEqual(result.returncode, 2)
        self.assertIn("reported an error: overloaded", result.stderr)


class SuggestTest(Fixture):
    def setUp(self):
        super().setUp()
        self.write([entry("Beta", NEW)], [], swept=OLD)
        (self.repo / "guide.md").write_text("Use a gamma line.\nUse a gamma line.\n")
        (self.repo / "code.py").write_text("omega = 1\n")
        self.git("add", ".")
        self.git("commit", "-qm", "x")

    def test_what_it_reads_and_prints(self):
        self.answers("CANDIDATE Gamma line: guide.md -- a marker\n"
                     "CANDIDATE beta: guide.md -- defined already\nnoise")
        said = self.ok("suggest", "--direct")
        self.assertTrue(said.endswith(
            "claude.ai\nCANDIDATE Gamma line: guide.md -- a marker\n"), said)
        text = self.calls()[0]["text"]
        self.assertIn("Terms already defined:\nBeta\n", text)
        self.assertIn("== guide.md\nUse a gamma line.", text)
        self.assertEqual(text.count("gamma"), 1)
        self.assertNotIn("omega", text)
        self.assertNotIn("recent.md", text)
        self.assertEqual(self.ok("suggest", "--prompt").count("gamma line"), 1)

    def test_a_git_setting_does_not_hide_the_lines(self):
        self.git("config", "diff.noprefix", "true")
        self.assertIn("== guide.md", self.ok("suggest", "--prompt"))

    def test_the_whole_day_of_the_sweep_is_read(self):
        # git takes the time of a date without one from the clock.
        day = (TODAY - datetime.timedelta(days=3)).isoformat()
        (self.repo / "early.md").write_text("Use a delta line.\n")
        self.git("add", ".")
        self.environment["GIT_COMMITTER_DATE"] = f"{day}T00:00:00"
        self.git("commit", "-qm", "early")
        self.assertIn("delta line", self.ok("suggest", "--prompt", "--since", day))
        self.write([entry("Beta", NEW)], [], swept=day)
        self.assertIn("delta line", self.ok("suggest", "--prompt"))
        after = (TODAY - datetime.timedelta(days=2)).isoformat()
        self.assertNotIn("delta line", self.ok("suggest", "--prompt", "--since",
                                               after))
        self.assertIn("delta line", self.ok("suggest", "--prompt", "--since",
                                            "5 days ago"))

    def test_nothing_added_calls_nothing(self):
        self.config('added = ["absent"]\n')
        self.assertIn("no candidate concepts", self.ok("suggest", "--direct"))
        self.assertEqual(self.calls(model_only=False), [])

    def test_a_long_input_is_cut_and_says_so(self):
        (self.repo / "long.md").write_text("".join(
            f"{'word ' * 999}{number}\n" for number in range(10)))
        self.git("add", ".")
        self.git("commit", "-qm", "y")
        result = self.run_("suggest", "--prompt")
        self.assertIn("input capped at 8000 words", result.stderr)

    def test_no_sweep_date(self):
        self.write([], [], swept=None)
        self.assertEqual(self.run_("suggest", "--prompt").returncode, 1)
        self.assertIn("== guide.md", self.ok("suggest", "--prompt", "--since",
                                             OLD))


class PagesTest(Fixture):
    def test_rotate(self):
        self.write([entry("Newest", "2026-03-01"), entry("Middle", "2026-02-01"),
                    entry("Oldest", "2026-01-01")],
                   [entry("Aardvark", "2025-01-01"), entry("Zebra", "2025-01-01")])
        before = self.recent.read_text()
        self.assertIn("within 1000 words", self.ok("rotate"))
        limit = concepts.words(page("Recent", [entry("Newest", NEW)], NEW))
        self.config(f"words = {limit}\n")
        result = self.run_("rotate", "--check")
        self.assertEqual((result.returncode, self.recent.read_text()),
                         (1, before))
        self.assertIn("moving to the glossary: Oldest, Middle",
                      self.ok("rotate"))
        self.assertLessEqual(concepts.words(self.recent.read_text()), limit)
        text = self.glossary.read_text()
        self.assertEqual([item.term for item in concepts.split_page(text)[1]],
                         ["Aardvark", "Middle", "Oldest", "Zebra"])
        self.assertIn(f"_Last modified: {TODAY.isoformat()}_", text)

    def test_pages_in_another_place(self):
        self.config('recent = "docs/new.md"\nglossary = "docs/all.md"\n')
        (self.repo / "docs").mkdir()
        self.recent.rename(self.repo / "docs/new.md")
        self.glossary.rename(self.repo / "docs/all.md")
        self.assertIn("## Beta  [docs/new.md", self.ok("brief"))

    def test_brief_has_only_what_is_due(self):
        self.write([entry("Fresh", NEW), entry("Stale", OLD)], [])
        said = self.ok("brief")
        self.assertNotIn("## Fresh", said)
        self.assertIn("src.txt (line 2):\n    one\n    two alpha three", said)
        self.assertIn("## Fresh", self.ok("brief", "--all"))

    def test_checked_and_swept(self):
        self.ok("checked", "Beta")
        dates = {item.term: item.checked for item
                 in concepts.split_page(self.recent.read_text())[1]}
        self.assertEqual(dates, {"Beta": TODAY.isoformat(), "Alpha": OLD})
        self.assertEqual(self.run_("checked", "Absent").returncode, 1)
        self.ok("swept")
        self.assertEqual(concepts.swept_date(self.recent.read_text()),
                         TODAY.isoformat())
        self.write([], [], swept=None)
        self.assertEqual(self.run_("swept").returncode, 1)

    def test_a_page_is_written_back_as_it_was(self):
        text = self.recent.read_text()
        self.assertEqual(concepts.join_page(*concepts.split_page(text)), text)

    def test_what_a_check_of_the_pages_imports(self):
        good = concepts.split_page(self.recent.read_text())[1][0]
        self.assertEqual(good.problems(TODAY), [])
        self.assertTrue(concepts.anchor_found(self.repo, good))
        self.assertEqual(concepts.missing_paths(self.repo, good), [])
        self.assertTrue(concepts.due(good, TODAY, concepts.REVIEW_DAYS))
        bad = concepts.Entry(entry("Bad", NEW, OLD, "gone", "`nope.md`"))
        self.assertFalse(concepts.anchor_found(self.repo, bad))
        self.assertEqual(concepts.missing_paths(self.repo, bad), ["nope.md"])
        self.assertEqual(bad.problems(TODAY),
                         ["Checked date is before Introduced date"])
        self.assertEqual(len(concepts.Entry("### Bare\n").problems(TODAY)), 4)

    def test_refusals(self):
        self.config('page = "x"\n')
        self.refused("takes only", "brief")
        self.config('words = "x"\n')
        self.refused("wrong type", "brief")
        self.config('recent = "absent.md"\n')
        self.refused("absent.md", "rotate")
        self.refused("above 0", "review", "--runs", "0", "--prompt")

    def test_inherited_git_dir_does_not_redirect_it(self):
        self.assertIn("## Beta", self.ok("brief", GIT_DIR=str(ROOT / ".git")))


if __name__ == "__main__":
    unittest.main()
