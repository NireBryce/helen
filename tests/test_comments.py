"""plain-prose's comments.py."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / ".agents/skills/plain-prose/scripts/comments.py"
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.environ["GIT_CONFIG_GLOBAL"], GIT_CONFIG_NOSYSTEM="1")
PYTHON = '''"""Module doc,
second line."""
import os  # trailing comment

VALUE = """not a docstring"""


def run():
    """Function doc."""
    # whole-line comment
    return "# not a comment"


class Box:
    """Class doc."""
'''
SHELL = '''#!/bin/sh
# a comment
echo "# not a comment"  # trailing, left out
  # indented comment
'''


class CommentsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.outside = Path(os.path.realpath(temporary.name))
        self.repo = self.outside / "repo"
        self.repo.mkdir()
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=ENV, check=True)

    def write(self, name, text, track=True):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode())
        if track:
            self.git("add", name)

    def run_(self, *args, repo=None):
        return subprocess.run(
            ["python3", str(SCRIPT), "--repo", str(repo or self.repo), *args],
            cwd=self.outside, env=ENV, capture_output=True, text=True)

    def lines(self, *args):
        result = self.run_(*args)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return result.stdout.splitlines()

    def test_a_git_hook_does_not_send_it_to_another_repository(self):
        self.write("a.py", "# here\n")
        other = self.outside / "other"
        subprocess.run(["git", "init", "-q", str(other)], env=ENV, check=True)
        result = subprocess.run(["python3", str(SCRIPT), "--repo", str(self.repo)],
                                env={**ENV, "GIT_DIR": str(other / ".git")},
                                capture_output=True, text=True)
        self.assertEqual(result.stdout, "a.py:1: # here\n", result.stderr)

    def test_python_comments_and_docstrings(self):
        self.write("src/mod.py", PYTHON)
        self.assertEqual(self.lines(), [
            'src/mod.py:1: """Module doc,', 'src/mod.py:2: second line."""',
            "src/mod.py:3: # trailing comment", 'src/mod.py:9: """Function doc."""',
            "src/mod.py:10: # whole-line comment", 'src/mod.py:15: """Class doc."""'])

    def test_a_form_feed_does_not_move_a_docstring(self):
        self.write("mod.py", 'import os\n\x0c\ndef run():\n    """Function doc."""\n')
        self.assertEqual(self.lines(), ['mod.py:4: """Function doc."""'])

    def test_shell_nix_and_a_first_line_that_names_the_language(self):
        self.write("hook", SHELL)
        self.write("tool", "#!/usr/bin/env python3\n# python here\n")
        self.write("flake.nix", "# a flake\n{ } # left out\n")
        self.write("notes.md", "# A heading\n")
        self.assertEqual(self.lines(), [
            "flake.nix:1: # a flake", "hook:2: # a comment", "hook:4: # indented comment",
            "tool:1: #!/usr/bin/env python3", "tool:2: # python here"])

    def test_grep_ignores_the_case_of_letters(self):
        self.write("mod.py", PYTHON)
        self.assertEqual(self.lines("--grep", "WHOLE-LINE"),
                         ["mod.py:10: # whole-line comment"])

    def test_paths_choose_files(self):
        self.write("one/a.sh", "# one\n")
        self.write("two/b.sh", "# two\n")
        self.write("two/new.sh", "# new\n", track=False)
        self.assertEqual(self.lines("two"), ["two/b.sh:1: # two"])
        self.assertEqual(self.lines("two/new.sh"), ["two/new.sh:1: # new"])
        self.assertEqual(self.lines("one", "one/a.sh"), ["one/a.sh:1: # one"])

    def test_a_file_that_cannot_be_read_is_named_and_the_others_are_printed(self):
        self.write("bad.py", "def (:\n")
        self.write("bytes.sh", b"# \xff\n")
        self.write("good.sh", "# good\n")
        result = self.run_()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "good.sh:1: # good\n")
        self.assertIn("bad.py: not read", result.stderr)
        self.assertIn("bytes.sh: not read", result.stderr)

    def test_refusals(self):
        self.write("a.sh", "# one\n")
        (self.outside / "b.sh").write_text("# outside\n")
        for args, status in ((["no-such-file.py"], 1), (["../b.sh"], 1),
                             (["--grep", "("], 2), (["--grep"], 2)):
            with self.subTest(args=args):
                result = self.run_(*args)
                self.assertEqual((result.returncode, result.stdout), (status, ""))
        self.assertEqual(self.run_(repo=self.outside).returncode, 1)


if __name__ == "__main__":
    unittest.main()
