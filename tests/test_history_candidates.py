"""wiki-history-sweep's history_candidates.py."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / "plugins/docs-hygiene/skills/wiki-history-sweep"
          / "scripts/history_candidates.py")
STORY = "The old timer was removed. It was superseded on 2026-01-02."


class HistoryCandidatesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(os.path.realpath(temporary.name)) / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.page("wiki/plain.md", "## How it runs\n\nIt runs each day.\n")

    def page(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# Page\n\n{text}")

    def config(self, text):
        self.page(".helen/config.toml", "")
        (self.repo / ".helen/config.toml").write_text(
            f"[wiki-history-sweep]\n{text}")

    def run_(self, *args, env=None):
        return subprocess.run(["python3", str(SCRIPT), "--repo",
                               str(self.repo / "wiki"), *args],
                              capture_output=True, text=True,
                              env=dict(os.environ, **(env or {})))

    def listed(self, *args, **more):
        result = self.run_(*args, **more)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_a_finished_story_is_listed_and_a_plain_section_is_not(self):
        self.page("wiki/timer.md", f"## How it runs\n\nIt runs.\n\n## Before\n\n{STORY}\n")
        said = self.listed()
        self.assertIn("[ 7] wiki/timer.md:7  (3 lines)  -> timer-history.md "
                      "(would be new)\n     Before\n     markers: dated, "
                      "superseded, was removed\n", said)
        self.assertNotIn("How it runs", said)
        self.assertIn("1 candidate sections", said)

    def test_a_comment_in_a_code_block_is_not_a_heading(self):
        for fence in ("```", "~~~~"):
            self.page("wiki/code.md", f"## Setup\n\n{fence}sh\n## retired: superseded\nls\n"
                      f"{fence}\n\n## After (historical)\n\nIt ran.\n")
            said = self.listed()
            self.assertIn("After (historical)", said)
            self.assertNotIn("     retired: superseded", said)

    def test_inline_code_in_three_backticks_is_not_a_code_block(self):
        self.page("wiki/code.md", "## Setup\n\n```ls``` lists.\n\n"
                  "## After (historical)\n\nIt ran.\n")
        self.assertIn("After (historical)", self.listed())

    def test_the_highest_score_comes_first(self):
        self.page("wiki/one.md", "## One\n\nIt used to run.\n")
        self.page("wiki/two.md", "## Two (historical)\n\nIt ran.\n")
        said = self.listed()
        self.assertLess(said.index("two.md"), said.index("one.md"))
        self.assertNotIn("one.md", self.listed("--min", "6"))

    def test_words_about_the_present_lower_the_score(self):
        self.page("wiki/one.md", "## One\n\nIt used to fail. It still applies.\n")
        self.assertEqual(self.listed(), "no candidate sections\n")
        # A heading that says it is finished outweighs them.
        self.page("wiki/one.md", "## 3. Done -- moved\n\nConfirmed live.\n")
        self.assertIn("heading: Done", self.listed())

    def test_the_pages_that_are_left_out(self):
        for name in ("a-history.md", "a-for-agents.md"):
            self.page(f"wiki/{name}", f"## Before\n\n{STORY}\n")
        (self.repo / "wiki/README.md").symlink_to("plain.md")
        self.page("wiki/plain.md", f"## Contents\n\n{STORY}\n\n## See also\n\n{STORY}\n")
        self.assertEqual(self.listed(), "no candidate sections\n")
        self.assertIn("a-history.md", self.listed("--page", "wiki/a-history.md"))
        self.config('skip = ["wiki/log/*"]\n')
        self.page("wiki/log/x.md", f"## Before\n\n{STORY}\n")
        said = self.listed()
        self.assertIn("a-history.md", said)
        self.assertNotIn("x.md", said)

    def test_where_the_history_goes(self):
        for name in ("topics/one.md", "topics/deep/two.md"):
            self.page(f"wiki/{name}", f"## Before\n\n{STORY}\n")
        self.page("wiki/topics/one-history.md", "")
        self.config('companion = ["wiki/topics/*"]\n')
        said = self.listed()
        self.assertIn("-> one-history.md\n", said)
        self.assertIn("-> no page of its own: ask where it goes\n", said)

    def test_another_directory(self):
        self.config('wiki = "docs"\n')
        self.assertIn("there is no directory docs", self.run_().stderr)
        self.page("docs/one.md", f"## Before\n\n{STORY}\n")
        self.assertIn("docs/one.md:3", self.listed())

    def test_refusals(self):
        self.assertEqual(self.run_("--page", "wiki/absent.md").returncode, 2)
        for text, message in (('pages = "x"\n', "takes only"),
                              ('skip = "x"\n', "wrong type")):
            self.config(text)
            result = self.run_()
            self.assertEqual(result.returncode, 1)
            self.assertIn(message, result.stderr)

    def test_inherited_git_dir_does_not_redirect_it(self):
        self.assertEqual(self.listed(env={"GIT_DIR": str(ROOT / ".git")}),
                         "no candidate sections\n")


if __name__ == "__main__":
    unittest.main()
