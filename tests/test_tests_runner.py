"""scripts/tests.py, on a made-up folder of tests."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PASSES = """import unittest
class T(unittest.TestCase):
    def test_one(self):
        pass
    def test_two(self):
        pass
"""
FAILS = """import unittest
class T(unittest.TestCase):
    def test_three(self):
        self.fail("planted failure")
"""


class Runner(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        (self.repo / "tests").mkdir()
        (self.repo / "tests/__init__.py").write_text("")
        (self.repo / "tests/test_good.py").write_text(PASSES)
        (self.repo / "tests/test_bad.py").write_text(FAILS)

    def run_tests(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts/tests.py"), "--repo", str(self.repo), *args],
            capture_output=True, text=True)

    def test_a_failing_file_is_named_and_shown(self):
        done = self.run_tests()
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("planted failure", done.stdout)
        self.assertIn("Ran 3 tests in 2 file(s)", done.stdout)
        self.assertIn("FAILED: tests.test_bad", done.stdout)

    def test_only_the_named_file_runs(self):
        for name in ("test_good", "tests.test_good", "tests/test_good.py"):
            with self.subTest(name=name):
                done = self.run_tests(name)
                self.assertEqual(done.returncode, 0, done.stdout)
                self.assertIn("Ran 2 tests in 1 file(s)", done.stdout)

    def test_a_name_that_is_no_test_file_is_refused(self):
        done = self.run_tests("test_missing")
        self.assertEqual(done.returncode, 2)
        self.assertIn("test_missing", done.stderr)
