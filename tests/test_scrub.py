"""move-skill-to-helen's scrub.py, with a source repository made here."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / ".agents/skills/move-skill-to-helen/scripts/scrub.py"
CONFIG = '[move-skill]\nprivate = ["myhost", "ann"]\n'


class ScrubTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(os.path.realpath(temporary.name))
        self.source = self.tmp / "source"
        self.source.mkdir()
        subprocess.run(["git", "init", "-q", str(self.source)], check=True)
        self.config(CONFIG)

    def config(self, text, folder=".helen"):
        path = self.source / folder / "config.toml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def run_(self, *paths, text=""):
        return subprocess.run(["python3", str(SCRIPT), "--source",
                               str(self.source), *map(str, paths)],
                              input=text, capture_output=True, text=True)

    def scrub(self, text):
        return self.run_("-", text=text)

    def test_a_skill_with_a_host_name_in_it_fails(self):
        skill = self.tmp / "skills" / "demo"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("# Demo\n\nRun it on MyHost first.\n")
        result = self.run_(skill)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(f"PRIVATE {skill / 'SKILL.md'}:3: listed name MyHost",
                      result.stdout)

    def test_each_private_kind_fails(self):
        for line in ("see ts-myhost.local", "mail me@corp.test.org",
                     "in /home/bob/work", "in /Users/bob", "at 10.1.2.3",
                     "at fd7a:115c:a1e0::1", "on box.tail1234.ts.net",
                     "-----BEGIN OPENSSH PRIVATE KEY-----"):
            with self.subTest(line=line):
                result = self.scrub(line + "\n")
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("PRIVATE standard input:1:", result.stdout)

    def test_placeholders_pass(self):
        for line in ("annual planning", "user@example.com", "t@example.invalid",
                     "noreply@github.com", "git@github.com:me/mine.git",
                     "/home/USER/x", "/home/user/x",
                     "127.0.0.1", "0.0.0.0", "::1", "192.0.2.7", "2001:db8::1",
                     "at 03:21:07", "Python 3.11.4", "a::b"):
            with self.subTest(line=line):
                result = self.scrub(line + "\n")
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertNotIn("PRIVATE", result.stdout)

    def test_local_text_is_listed_and_does_not_fail(self):
        result = self.scrub("As §12 says, run `just check` (#45, 2026-01-02), "
                            "see wiki/a.md.\n")
        self.assertEqual(result.returncode, 0, result.stdout)
        for text in ("lesson number §12", "recipe just check",
                     "issue or PR #45", "date 2026-01-02",
                     "path of one repository wiki/a.md"):
            self.assertIn(text, result.stdout)
        self.assertNotIn("recipe", self.scrub("just run it\n").stdout)

    def test_a_marked_line_is_accepted_except_for_a_listed_name(self):
        self.assertEqual(
            self.scrub("10.1.2.3 <!-- scrub: allow -->\n").returncode, 0)
        self.assertEqual(
            self.scrub("myhost <!-- scrub: allow -->\n").returncode, 1)

    def test_a_listed_name_in_the_path_counts_only_below_the_argument(self):
        folder = self.tmp / "ann" / "skills" / "demo"
        folder.mkdir(parents=True)
        (folder / "a.md").write_text("fine\n")
        self.assertEqual(self.run_(folder).returncode, 0)
        (folder / "ann.md").write_text("fine\n")
        result = self.run_(folder)
        self.assertEqual(result.returncode, 1)
        self.assertIn("in the path", result.stdout)

    def test_refuses_when_a_pass_would_mean_nothing(self):
        for config in ("skills = []\n", "[move-skill]\nprivate = []\n",
                       '[move-skill]\nprivate = "myhost"\n'):
            self.config(config)
            result = self.scrub("fine\n")
            self.assertEqual(result.returncode, 1)
            self.assertIn("private names", result.stderr)
        (self.source / ".helen/config.toml").unlink()
        self.assertIn("exactly one of", self.scrub("fine\n").stderr)
        self.config(CONFIG, ".agents/.helen")
        self.assertEqual(self.scrub("fine\n").returncode, 0)
        self.assertIn("refusing: no ", self.run_(self.tmp / "gone").stderr)
        (self.tmp / "empty").mkdir()
        self.assertIn("holds no files", self.run_(self.tmp / "empty").stderr)


if __name__ == "__main__":
    unittest.main()
