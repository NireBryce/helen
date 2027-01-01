"""Runs each chapter of the book that has walk-through blocks, and compares what each
command prints with what the chapter shows.

A chapter marks its blocks with HTML comments, which GitHub and mdBook do not show. Each
one is for the fenced block after it:

    <!-- walkthrough: run -->        each line that starts with `$ ` is a command, and
                                     the lines under it are what it prints
    <!-- walkthrough: file PATH -->  the block is the whole content of PATH, from the
                                     directory that the last `cd` moved to

A `console` block without a comment is an error, so every output in the book is checked.
Each chapter runs in its own empty directory, and each command in a new bash. The runner
handles `cd DIR` and `echo $?` itself.

The tests need no network, because git is set to clone
`https://github.com/NireBryce/helen` from a copy of this checkout, uncommitted changes
included. The copy has a different commit than the chapter shows, and `compare` prints a
different key. The runner accepts any commit or key where the chapter shows one, and then
uses the real one wherever the chapter repeats it.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHAPTERS = sorted((ROOT / "book/src").glob("*.md"))
SOURCE = "https://github.com/NireBryce/helen"
MARK = re.compile(r"<!-- walkthrough: (run|file (\S+)) -->")
# A commit as helen prints it, or a key.
HASH = re.compile(r"\b(?:[0-9a-f]{12}|[0-9a-f]{10})\b")


class ChapterError(Exception):
    """A block that the runner cannot use."""


def blocks(text):
    """[(line number, path or None, lines)] of the marked blocks."""
    lines, found, mark = text.splitlines(), [], None
    position = 0
    while position < len(lines):
        line = lines[position]
        position += 1
        match = MARK.fullmatch(line)
        if match:
            mark = match
        elif line.startswith("```"):
            start, body = position, []
            while position < len(lines) and lines[position] != "```":
                body.append(lines[position])
                position += 1
            position += 1
            if mark:
                found.append((start, mark[2], body))
            elif line == "```console":
                raise ChapterError(f"line {start}: a console block has no "
                                   "`walkthrough: run` comment")
            mark = None
        elif line.strip() and mark:
            raise ChapterError(f"line {position}: no block follows the comment")
        elif "walkthrough:" in line:
            raise ChapterError(f"line {position}: not a comment of a walk-through")
    return found


def pair_hashes(shown, printed, known):
    """The shown line with the printed hashes in it, or as it is when they cannot
    belong together. Adds each new pair to `known`."""
    ours, theirs = HASH.findall(shown), HASH.findall(printed)
    if len(ours) == len(theirs):
        for one, other in zip(ours, theirs):
            if len(one) == len(other):
                known.setdefault(one, other)
    return HASH.sub(lambda match: known.get(match[0], match[0]), shown)


def run_chapter(text, directory, environment):
    """What differs, one string for each command."""
    place, status, known, wrong = Path(directory), 0, {}, []
    for number, path, body in blocks(text):
        if path:
            (place / path).parent.mkdir(parents=True, exist_ok=True)
            (place / path).write_text("\n".join(body) + "\n")
            continue
        steps = []
        for line in body:
            if line.startswith("$ "):
                steps.append((line[2:], []))
            elif steps:
                steps[-1][1].append(line)
            else:
                raise ChapterError(f"line {number}: output before a command")
        for command, shown in steps:
            command = HASH.sub(lambda match: known.get(match[0], match[0]), command)
            if command.startswith("cd "):
                place, printed = place / command[3:], []
            elif command == "echo $?":
                printed = [str(status)]
            else:
                result = subprocess.run(
                    ["bash", "-c", command], cwd=place, env=environment, text=True,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                status, printed = result.returncode, result.stdout.splitlines()
            if len(shown) == len(printed):
                shown = [pair_hashes(*lines, known) for lines in zip(shown, printed)]
            if shown != printed:
                wrong.append(f"line {number}, `{command}`\n  the chapter shows: {shown}"
                             f"\n  it prints: {printed}")
    return wrong


def copy_of_helen(directory):
    """This checkout as a repository with one commit on `main`."""
    copy = Path(directory) / "helen"
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, check=True, capture_output=True, text=True).stdout
    for name in filter(None, listed.split("\0")):
        if (ROOT / name).is_symlink() or (ROOT / name).is_file():
            (copy / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, copy / name, follow_symlinks=False)
    environment = dict(
        os.environ, GIT_CONFIG_GLOBAL=os.environ["GIT_CONFIG_GLOBAL"], GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_COUNT="2", GIT_CONFIG_KEY_0="init.defaultBranch",
        GIT_CONFIG_VALUE_0="main", GIT_CONFIG_KEY_1=f"url.{copy}.insteadOf",
        GIT_CONFIG_VALUE_1=SOURCE, PYTHONDONTWRITEBYTECODE="1",
        **{f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER")
           for what, value in (("NAME", "t"), ("EMAIL", "t@example.invalid"))})
    for command in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "copy"]):
        subprocess.run(["git", *command], cwd=copy, env=environment, check=True)
    return environment


class BookTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.environment = copy_of_helen(os.path.realpath(temporary.name))

    def run_text(self, text):
        with tempfile.TemporaryDirectory() as directory:
            return run_chapter(text, directory, self.environment)

    def test_each_chapter_shows_what_the_commands_print(self):
        ran = 0
        for path in CHAPTERS:
            with self.subTest(chapter=path.name):
                text = path.read_text()
                if blocks(text):
                    ran += 1
                    self.assertEqual("\n".join(self.run_text(text)), "")
        self.assertGreater(ran, 1)

    def test_a_wrong_output_is_found(self):
        block = "<!-- walkthrough: run -->\n```console\n$ echo {}\n{}\n```\n"
        self.assertEqual(self.run_text(block.format("one", "one")), [])
        self.assertTrue(self.run_text(block.format("one", "two")))
        self.assertTrue(self.run_text(block.format("one", "one\ntwo")))

    def test_a_hash_is_paired_once_and_goes_into_later_commands(self):
        def chapter(*lines):
            return "\n".join(["<!-- walkthrough: run -->", "```console", *lines,
                              "```"])
        shown, printed, other = "a" * 10, "b" * 10, "c" * 10
        self.assertEqual(self.run_text(chapter(
            f"$ printf 'key %s\\n' $(printf 'b%.0s' {{1..10}})", f"key {shown}",
            f"$ echo {shown}", shown,
            f"$ echo {shown} | tr b x", "x" * 10)), [])
        self.assertTrue(self.run_text(chapter(
            f"$ echo {printed}", shown, f"$ echo {other}", shown)))

    def test_an_unmarked_block_is_refused(self):
        for text in ("```console\n$ true\n```\n",
                     "<!-- walkthrough: rnu -->\n```console\n$ true\n```\n",
                     "<!-- walkthrough: run -->\ntext\n"):
            with self.subTest(text=text), self.assertRaises(ChapterError):
                blocks(text)


if __name__ == "__main__":
    unittest.main()
