"""scripts/compare_guards.py finds a mistake in git-guard. Each test plants one that was made in
a real change, or a smaller one, and compares the result with the guard of this checkout."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

# Its worker processes import the script by this name.
from scripts import compare_guards
from tests.test_docs import load
from tests.test_helen import git, write

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts/compare_guards.py"
COUNT = 1500


@unittest.skipUnless(shutil.which("git"), "needs git")
class CompareTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.tmp = Path(temporary.name)
        cls.tool = compare_guards
        cls.scripts = cls.tool.scripts_here(ROOT)
        cls.good = cls.tool.fill_in(cls.scripts, cls.tmp / "good")

    def compare_with(self, name, old, new):
        """The guard of this checkout, and the same one with a text replaced."""
        guard = self.scripts["git_guard.py"]
        self.assertEqual(guard.count(old), 1, f"git_guard.py changed: {old!r}")
        bad = self.tool.fill_in(
            {**self.scripts, "git_guard.py": guard.replace(old, new)}, self.tmp / name)
        return self.tool.compare(self.good, bad, COUNT)

    def test_the_same_guard_gives_the_same_answers(self):
        self.assertEqual(self.tool.compare(self.good, self.good, COUNT),
                         {"weaker": [], "stricter": []})

    def test_a_second_command_that_is_not_seen_any_more(self):
        """The first correction in pull request 96 joined the lines of a text."""
        found = self.compare_with(
            "joined", "    for part in SEPARATORS.split(text):\n",
            '    for part in SEPARATORS.split(text.replace("\\\\\\n", " ")):\n')
        self.assertTrue(found["weaker"])

    def test_a_reason_that_another_one_hides(self):
        """In helen 0.2.8, the ask about a URL came in place of a more serious one."""
        found = self.compare_with(
            "hidden", 'both = f"{reason}\\n\\nAlso: {UNNAMED}" if reason else UNNAMED',
            "both = UNNAMED")
        self.assertTrue(found["weaker"])
        self.assertTrue(all(before[0] == after[0] == "ask"
                            for _, _, before, after in found["weaker"]))

    def test_a_rule_that_is_gone(self):
        found = self.compare_with("rule", 'git.name == "stash" and', "False and")
        self.assertTrue(any("stash drop" in command for command, *_ in found["weaker"]))

    def test_a_new_rule_is_stricter_and_not_weaker(self):
        guard = self.scripts["git_guard.py"]
        old = 'git.name == "stash" and git.args[:1] in (["drop"], ["clear"])'
        self.assertEqual(guard.count(old), 1)
        without = self.tool.fill_in({**self.scripts, "git_guard.py": guard.replace(
            old, "False")}, self.tmp / "without")
        found = self.tool.compare(without, self.good, COUNT)
        self.assertEqual(found["weaker"], [])
        # A `stash drop` in a text is found by a pattern, which both versions have.
        self.assertTrue(found["stricter"])

    def test_every_kind_of_part_is_used(self):
        """A part that no command has would test nothing."""
        written = "\n".join(command for seed in range(20)
                            for command, _ in self.tool.commands(seed))
        for part in (*self.tool.OPTIONS, *self.tool.MENTIONS, *self.tool.OTHERS):
            with self.subTest(part=part):
                self.assertIn(part.strip(), written)
        for part in (*self.tool.RUN_BY_GIT, *self.tool.WRAPPERS):
            with self.subTest(part=part):
                self.assertIn(part.split("%s")[0], written)

    def test_each_reason_of_the_guard_has_a_start_of_its_own(self):
        """`is_weaker` tells the reasons apart by their start."""
        guard = load(self.good / "git_guard.py")
        starts = [reason[:self.tool.REASON_START] for _, _, reason in guard.ASKS]
        self.assertEqual(len(starts), len(set(starts)))

    def test_a_weaker_answer_on_purpose(self):
        repo = self.tmp / "repo"
        repo.mkdir()
        git(repo, "init", "-q", "-b", "main")
        write(repo / "a", "x\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "first\n\nGuard-weaker: from before the branch")
        base = git(repo, "rev-parse", "HEAD")
        git(repo, "commit", "-q", "--allow-empty", "-m", "a\n\nThe Guard-weaker: line is a line")
        self.assertEqual(self.tool.deliberate(repo, base), [])
        git(repo, "commit", "-q", "--allow-empty", "-m",
            "b\n\nGuard-weaker: nobody needs it\n\nCo-Authored-By: Claude")
        self.assertEqual(self.tool.deliberate(repo, base), ["nobody needs it"])

    def test_the_command_on_this_checkout(self):
        done = subprocess.run(["python3", str(SCRIPT), "--base", "HEAD", "--count", "250"],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
