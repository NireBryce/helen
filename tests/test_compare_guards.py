"""scripts/compare_guards.py finds a mistake in git-guard. Each test plants one that was made in
a real change, or a smaller one, and compares the result with the guard of this checkout."""
import os
import shutil
import subprocess
import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest import mock

# Its worker processes import the script by this name.
from scripts import compare_guards
from tests.test_docs import load
from tests.test_helen import git, write

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts/compare_guards.py"
COUNT = 1000
# A command with a variable that is not read at all, and a script for bash that is taken for
# the message of a commit.
PLANTED_IN_HELPERS = (
    ("shell_vars.py", 'return "\\n".join([*kept, substitute(rest, known)])', 'return ""'),
    ("heredoc_data.py", "if not any(reader.match(head) for reader in MESSAGE_READERS):",
     "if False:"))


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

    def compare_with(self, name, old, new, file="git_guard.py"):
        """The guard of this checkout, and the same one with a text replaced."""
        text = self.scripts[file]
        self.assertEqual(text.count(old), 1, f"{file} changed: {old!r}")
        bad = self.tool.fill_in({**self.scripts, file: text.replace(old, new)}, self.tmp / name)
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

    def test_each_reason_of_the_guard_is_given(self):
        """A rule that no command reaches could go, and the comparison would not see it."""
        guard = load(self.good / "git_guard.py")
        with tempfile.TemporaryDirectory() as scratch:
            places = {name: f"{scratch}/{name}" for name in ("dirty", "clean")}
            for name, place in places.items():
                self.tool.make_repository(Path(place), name == "dirty")
            with ProcessPoolExecutor(1) as pool:
                given = set(pool.submit(self.tool.answers, (
                    str(self.good), self.tool.SIMPLE, places)).result())
        text = "\n".join(reason for _, reason in given)
        for reason in [*(reason for _, _, reason in guard.ASKS), guard.UNNAMED,
                       "This resets a branch pointer", "This moves a branch back",
                       "This git command discards uncommitted work if the tree is dirty",
                       "This git command would discard uncommitted work"]:
            with self.subTest(reason=reason[:60]):
                self.assertTrue(reason in text)
        self.assertEqual({decision for decision, _ in given}, {"", "ask", "deny"})

    def test_a_mistake_in_each_helper(self):
        for file, old, new in PLANTED_IN_HELPERS:
            with self.subTest(file=file):
                self.assertTrue(self.compare_with(file, old, new, file)["weaker"])

    def test_a_guard_that_stops_with_an_error(self):
        """The hook asks then. The comparison goes on, also when the base has the error."""
        old = '    given = payload.get("tool_input")\n'
        text = self.scripts["git_guard.py"]
        self.assertEqual(text.count(old), 1)
        bad = self.tool.fill_in({**self.scripts, "git_guard.py": text.replace(
            old, old + '    if "stash" in str(given):\n        raise IndexError("x")\n')},
            self.tmp / "error")
        self.assertTrue(self.tool.compare(self.good, bad, COUNT)["stricter"])
        self.assertTrue(self.tool.compare(bad, self.good, COUNT)["weaker"])

    def test_the_variables_of_a_git_hook_change_nothing(self):
        repo = self.tmp / "of-the-hook"
        repo.mkdir()
        git(repo, "init", "-q", "-b", "main")
        git(repo, "commit", "-q", "--allow-empty", "-m", "first")
        head = git(repo, "rev-parse", "HEAD")
        with mock.patch.dict(os.environ, {"GIT_DIR": f"{repo}/.git",
                                          "GIT_INDEX_FILE": f"{repo}/.git/index"}):
            self.tool.make_repository(self.tmp / "made", False)
        self.assertEqual(git(repo, "rev-parse", "HEAD"), head)
        self.assertTrue((self.tmp / "made/.git").is_dir())

    def test_a_new_rule_is_stricter_and_not_weaker(self):
        guard = self.scripts["git_guard.py"]
        # The last rule, which takes the place of no other one.
        old = 'git.name == "push" and git.has("", "--mirror")'
        self.assertEqual(guard.count(old), 1)
        without = self.tool.fill_in({**self.scripts, "git_guard.py": guard.replace(
            old, "False")}, self.tmp / "without")
        found = self.tool.compare(without, self.good, COUNT)
        self.assertEqual(found["weaker"], [])
        # In a text, a pattern finds the command, and both versions have the pattern.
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
