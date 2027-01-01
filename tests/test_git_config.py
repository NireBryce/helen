"""What tests/__init__.py does for each test that starts git."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMMIT = """\
import subprocess, sys
import tests
for args in (["init", "-q"], ["config", "user.name", "t"],
             ["config", "user.email", "t@example.invalid"],
             ["commit", "-q", "--allow-empty", "-m", "one"]):
    subprocess.run(["git", "-C", sys.argv[1], *args], check=True)
"""
# The same, then a push to a bare repository, with git saying on stderr which programs it
# starts. A test can give git settings of its own in variables, as this one does.
TRACED = COMMIT.replace("import tests\n", """import tests, os
os.environ.update(GIT_TRACE="1", GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.autocrlf",
                  GIT_CONFIG_VALUE_0="false")
""") + """
subprocess.run(["git", "init", "-q", "--bare", sys.argv[2]], check=True)
subprocess.run(["git", "-C", sys.argv[1], "push", "-q", sys.argv[2], "HEAD:refs/heads/x"],
               check=True)
"""


class GitConfigTest(unittest.TestCase):
    def test_a_commit_is_not_signed_as_the_persons_config_says(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as repo:
            asked = Path(home, "asked")
            signer = Path(home, "signer")
            signer.write_text(f"#!/bin/sh\necho asked > '{asked}'\nexit 1\n")
            signer.chmod(0o755)
            config = Path(home, ".gitconfig")
            config.write_text(f"[commit]\n\tgpgsign = true\n[gpg]\n\tprogram = {signer}\n")
            # The config is given in both ways that a person can have it.
            for given in ({}, {"GIT_CONFIG_GLOBAL": str(config)}):
                with self.subTest(given=given):
                    result = subprocess.run(
                        [sys.executable, "-c", COMMIT, repo], cwd=ROOT, text=True,
                        capture_output=True, env={**os.environ, "HOME": home, **given})
                    self.assertFalse(asked.exists(), "git asked for a signature")
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_commit_and_a_push_start_no_maintenance(self):
        # Maintenance can still be at work in a repository when a test removes it.
        with tempfile.TemporaryDirectory() as repo, tempfile.TemporaryDirectory() as bare:
            result = subprocess.run([sys.executable, "-c", TRACED, repo, bare], cwd=ROOT,
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("receive-pack", result.stderr)    # the trace is on
            self.assertNotIn("maintenance run", result.stderr)


if __name__ == "__main__":
    unittest.main()
