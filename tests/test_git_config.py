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


if __name__ == "__main__":
    unittest.main()
