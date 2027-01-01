"""scripts/compare_guards.py finds a mistake in git-guard. Each test plants one that was made in
a real change, or a smaller one, and compares the result with the guard of this checkout."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# Its worker processes import the script by this name.
from scripts import compare_guards
from tests.test_docs import load
from tests.test_helen import git, write

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts/compare_guards.py"
COUNT = 500
# A command with a variable that is not read at all, and a script for bash that is taken for
# the message of a commit.
# What a correction could take away by mistake, with one form of a rule or one kind of file at a
# time. The first text is replaced by the second one.
PLANTED = {
    "stash clear": ('(["drop"], ["clear"])', '(["drop"],)'),
    "reflog delete": ('(["expire"], ["delete"])', '(["expire"],)'),
    "a file that git does not know": (
        "        paths, source = discard.paths, discard.source\n",
        "        paths, source = discard.paths, discard.source\n"
        '        if discard.lost == "untracked":\n            return []\n'),
    "a file that git ignores": ('"ignored": ("??", "!!")', '"ignored": ("??",)'),
    "a file that another branch has": ("            lines += self.overwritten(", "            ("),
    "a stash that comes back": ("        for stash in self.stashes:\n", "        for stash in ():\n"),
    "a redirect": ("if command.redirected or", "if"),
    "a group or a loop": (" or not command.alone:", ":"),
    "a program that does not wait": (
        'return "hookEventName" not in payload and "transcriptPath" not in payload',
        "return True"),
    "a step that is not routine": ("line.count == 1 and bool(git) and all(", "True or all("),
    "the deletion of a trunk": ("in TRUNKS for arg in git.args)", "in () for arg in git.args)"),
    "--pathspec-from-file": ('any(arg.startswith("--pathspec-from-file") for arg in git.args)', "False"),
}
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
        cls.seeds = cls.tool.batches(COUNT)
        cls.answers = cls.tool.all_answers(cls.good, cls.seeds)

    def changed(self, old, new, file="git_guard.py"):
        """The answers of the guard of this checkout with a text replaced."""
        text = self.scripts[file]
        self.assertEqual(text.count(old), 1, f"{file} changed: {old!r}")
        with tempfile.TemporaryDirectory(dir=self.tmp) as folder:
            return self.tool.all_answers(self.tool.fill_in(
                {**self.scripts, file: text.replace(old, new)}, Path(folder) / "hooks"),
                self.seeds)

    def compare_with(self, *change):
        return self.tool.differences(self.seeds, self.answers, self.changed(*change))

    def test_its_repositories_start_no_maintenance(self):
        # The script does not give git the config of the tests, so each repository has its own.
        folder = self.tmp / "repository"
        self.tool.make_repository(folder, changed=False)
        self.assertEqual(git(folder, "config", "--local", "maintenance.auto").strip(), "false")

    def test_the_same_guard_gives_the_same_answers(self):
        again = self.tool.all_answers(self.good, self.seeds)
        self.assertEqual(self.tool.differences(self.seeds, self.answers, again),
                         {"weaker": [], "stricter": []})

    def test_a_second_command_that_is_not_seen_any_more(self):
        """The first correction in pull request 96 joined the lines of a text."""
        found = self.compare_with(
            "    for part in SEPARATORS.split(text):\n",
            '    for part in SEPARATORS.split(text.replace("\\\\\\n", " ")):\n')
        self.assertTrue(found["weaker"])

    def test_a_reason_that_another_one_hides(self):
        """In helen 0.2.8, the ask about a URL came in place of a more serious one."""
        found = self.compare_with(
            'reason = "\\n\\nAlso: ".join([*reasons, *([UNNAMED] if unnamed else [])])',
            "reason = UNNAMED if unnamed else reasons[0]")
        self.assertTrue(found["weaker"])
        self.assertTrue(all(before[0] == after[0] == "ask"
                            for _, _, before, after in found["weaker"]))

    def test_a_rule_that_is_gone(self):
        found = self.compare_with('git.name == "stash" and', "False and")
        self.assertTrue(any("stash drop" in command for command, *_ in found["weaker"]))

    def test_each_reason_of_the_guard_is_given(self):
        """A rule that no command reaches could go, and the comparison would not see it."""
        guard = load(self.good / "git_guard.py")
        given = {answer for seed, batch in zip(self.seeds, self.answers)
                 if seed.startswith(self.tool.SIMPLE) for answer in batch}
        text = "\n".join(reason for _, reason in given)
        for reason in [*(reason for _, _, reason in guard.ASKS), guard.UNNAMED,
                       "This resets a branch pointer", "This moves a branch back",
                       "This git command discards uncommitted work if the tree is dirty",
                       "This git command would discard uncommitted work"]:
            with self.subTest(reason=reason[:60]):
                self.assertTrue(reason in text)
        self.assertEqual({decision for decision, _ in given}, {"", "ask", "deny"})

    def test_a_part_of_a_rule_that_is_gone(self):
        """These have to be found without the commands that chance puts together."""
        simple = [seed for seed in self.seeds if seed.startswith(self.tool.SIMPLE)]
        with mock.patch.object(self, "seeds", simple), \
                mock.patch.object(self, "answers", self.answers[:len(simple)]):
            for what, change in PLANTED.items():
                with self.subTest(what):
                    self.assertTrue(self.compare_with(*change)["weaker"])

    def test_a_mistake_in_each_helper(self):
        for file, old, new in PLANTED_IN_HELPERS:
            with self.subTest(file=file):
                self.assertTrue(self.compare_with(old, new, file)["weaker"])

    def test_a_guard_that_stops_with_an_error(self):
        """The hook asks then. The comparison goes on, also when the base has the error."""
        old = '    given = payload.get("tool_input")\n'
        bad = self.changed(
            old, old + '    if "stash" in str(given):\n        raise IndexError("x")\n')
        self.assertTrue(self.tool.differences(self.seeds, self.answers, bad)["stricter"])
        self.assertTrue(self.tool.differences(self.seeds, bad, self.answers)["weaker"])

    def test_the_harness_of_the_caller_changes_nothing(self):
        with mock.patch.dict(os.environ, {"GUARD_ASK_ENFORCED": "0"}):
            self.assertEqual(self.tool.all_answers(self.good, self.seeds), self.answers)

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
        without = self.changed('git.name == "push" and git.has("", "--mirror")', "False")
        found = self.tool.differences(self.seeds, without, self.answers)
        self.assertEqual(found["weaker"], [])
        # In a text, a pattern finds the command, and both versions have the pattern.
        self.assertTrue(found["stricter"])

    def test_every_kind_of_part_is_used(self):
        """A part that no command has would test nothing."""
        written = "\n".join(command for number in range(20)
                            for command, *_ in self.tool.commands(f"0-{number}"))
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
        git(repo, "commit", "-qm", "first\n\nGuard-weaker: 0123456789 from before the branch")
        base = git(repo, "rev-parse", "HEAD")
        git(repo, "commit", "-q", "--allow-empty", "-m",
            "a\n\nThe line Guard-weaker: 0123456789 x\nGuard-weaker: no key")
        self.assertEqual(self.tool.deliberate(repo, base), [])
        git(repo, "commit", "-q", "--allow-empty", "-m",
            "b\n\nGuard-weaker: abcdef0123 nobody needs it\n\nCo-Authored-By: Claude")
        self.assertEqual(self.tool.deliberate(repo, base), [("abcdef0123", "nobody needs it")])

    def test_the_key_is_for_exactly_these_answers(self):
        """A reason for one weaker answer does not excuse another one."""
        row = ("git stash drop", "a clean repository", ("ask", "This permanently"), ("", ""))
        other = ("git stash clear", *row[1:])
        self.assertEqual(self.tool.key_of([row, other]), self.tool.key_of([other, row]))
        keys = {self.tool.key_of(rows) for rows in (
            [row], [other], [row, other], [(*row[:2], ("deny", "This permanently"), ("", ""))])}
        self.assertEqual(len(keys), 4)
        # Nor does it excuse the loss of one more reason.
        first, second, third = (letter * 40 for letter in "abc")
        every = ("ask", "\n\nAlso: ".join([first, second, third]))
        self.assertNotEqual(*(self.tool.key_of([(*row[:2], every, ("ask", now))])
                              for now in (f"{first}\n\nAlso: {second}", first)))

    def test_the_paths_have_no_word_of_the_guard(self):
        """In a text, the guard took the folder `clean` for the word of `git clean`."""
        guard = load(self.good / "git_guard.py")
        self.assertTrue(guard.may_discard("xargs git -C /tmp/clean push -f"))
        for folder in self.tool.FOLDERS.values():
            self.assertFalse(guard.may_discard(f"xargs git -C /tmp/{folder} push -f"))

    def test_the_command_on_this_checkout(self):
        done = subprocess.run(["python3", str(SCRIPT), "--base", "HEAD", "--count", "250"],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
