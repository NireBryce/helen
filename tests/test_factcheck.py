"""scripts/factcheck.sh, with stand-ins for the programs that it runs, so that no test uses
the network."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/factcheck.sh"
COMMIT = re.search(r"factcheck@([0-9a-f]{40})",
                   (ROOT / ".github/workflows/check.yml").read_text())[1]
SOURCE = f"git+https://github.com/NireBryce/factcheck@{COMMIT}"


class Factcheck(unittest.TestCase):
    def run_with(self, programs, *args):
        """Runs the script with a PATH that has bash's tools and `programs`. Each of those
        prints its name and its arguments."""
        with tempfile.TemporaryDirectory() as folder:
            for tool in ("bash", "dirname", "sed"):
                os.symlink(shutil.which(tool), os.path.join(folder, tool))
            for name in programs:
                stub = Path(folder, name)
                stub.write_text(f'#!{shutil.which("bash")}\necho {name} "$@"\n')
                stub.chmod(0o755)
            return subprocess.run([shutil.which("bash"), str(SCRIPT), *args],
                                  capture_output=True, text=True, env={"PATH": folder})

    def test_the_flake_locks_the_commit_that_ci_installs(self):
        lock = json.loads((ROOT / "nix/flake.lock").read_text())
        self.assertEqual(lock["nodes"]["factcheck"]["locked"]["rev"], COMMIT)

    def test_it_takes_nix_first_then_uvx_then_pipx(self):
        for programs, expected in (
                (["nix", "uvx", "pipx", "factcheck"], f"nix --extra-experimental-features nix-command flakes "
                                                     f"run path:{ROOT}/nix#factcheck -- check"),
                (["uvx", "pipx", "factcheck"], f"uvx --from {SOURCE} factcheck check"),
                (["pipx", "factcheck"], f"pipx run --spec {SOURCE} factcheck check")):
            with self.subTest(programs=programs):
                self.assertEqual(self.run_with(programs).stdout, expected + "\n")

    def test_an_installed_factcheck_is_the_last_choice_and_gets_the_arguments(self):
        done = self.run_with(["factcheck"], "fix-contents", "a page.md")
        self.assertEqual(done.stdout, "factcheck fix-contents a page.md\n")

    def test_with_none_of_them_it_says_that_nothing_was_checked(self):
        done = self.run_with([])
        self.assertEqual(done.returncode, 75)
        self.assertIn("nothing was checked", done.stderr)
