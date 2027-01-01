"""`scripts/stamp.py`, in a throwaway copy of the parts of helen that it reads."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = {**{name: value for name, value in os.environ.items()
          if not name.startswith("GITHUB_")},
       "GIT_CONFIG_GLOBAL": os.environ["GIT_CONFIG_GLOBAL"], "GIT_CONFIG_NOSYSTEM": "1"}
SKILL = "plugins/plug/skills/one/SKILL.md"


class StampTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(os.path.realpath(temporary.name))
        for name in ("scripts/stamp.py", "scripts/helen.py", "managed-files/checks/skill-stamps.py"):
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, self.repo / name)
        self.set_version("0.1.9")
        self.write(SKILL, "# one\n\n_Version: 1_\n_Last modified: 2021-01-01_\n")
        self.write("managed-files/actions/pins.toml", "[pins]\n")
        self.git("init", "-q", "-b", "main")
        self.commit()
        self.git("update-ref", "refs/remotes/origin/experimental", "HEAD")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c",
                        "user.email=t@example.invalid", *args], check=True, env=ENV,
                       capture_output=True)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "change")

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def set_version(self, version):
        tool = self.repo / "scripts/helen.py"
        tool.write_text(re.sub(r'^VERSION = ".*"', f'VERSION = "{version}"',
                               tool.read_text(), flags=re.M))

    def version(self):
        return re.search(r'^VERSION = "(.*)"', (self.repo / "scripts/helen.py").read_text(),
                         re.M)[1]

    def run_(self, command, status=0, **env):
        result = subprocess.run([sys.executable, "-B", str(self.repo / "scripts/stamp.py"),
                                 command], capture_output=True, text=True,
                                env={**ENV, **env})
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_nothing_changed(self):
        self.assertEqual(self.run_("check"), "")
        self.write("README.md", "not shared\n")
        self.write("managed-files/actions/pins.toml", "[pins]\n[names]\n")
        self.assertEqual(self.run_("update"), "")

    def test_a_skill_changed(self):
        self.write("plugins/plug/skills/one/scripts/run.py", "1\n")
        said = self.run_("check", 1)
        self.assertIn(f"{SKILL}: changed, and still has version 1", said)
        self.assertIn("VERSION in scripts/helen.py is still 0.1.9", said)
        self.run_("update")
        self.assertEqual(self.version(), "0.1.10")
        self.assertIn("_Version: 2_", (self.repo / SKILL).read_text())
        self.commit()
        self.assertEqual(self.run_("check"), "")
        self.assertEqual(self.run_("update"), "")

    def test_a_skill_that_a_plugin_links_is_shared(self):
        self.write(".agents/skills/two/scripts/run.py", "1\n")
        link = self.repo / "plugins/plug/skills/two"
        link.symlink_to("../../../.agents/skills/two")
        self.commit()
        self.git("update-ref", "refs/remotes/origin/experimental", "HEAD")
        self.write(".agents/skills/two/scripts/run.py", "2\n")
        self.assertIn(".agents/skills/two/scripts/run.py changed", self.run_("check", 1))

    def test_a_skill_that_no_plugin_links_is_not_shared(self):
        self.write(".agents/skills/own/scripts/run.py", "1\n")
        self.assertEqual(self.run_("check"), "")

    def test_another_shared_file_changed(self):
        self.write("managed-files/hooks/guard/guard.sh", "x\n")
        self.assertIn("managed-files/hooks/guard/guard.sh changed", self.run_("check", 1))

    def test_helen_itself_changed(self):
        tool = self.repo / "scripts/helen.py"
        tool.write_text(tool.read_text() + "# more\n")
        self.assertIn("scripts/helen.py changed", self.run_("check", 1))
        self.run_("update")
        self.run_("check")

    def test_a_version_that_somebody_raised_stays(self):
        self.write("managed-files/hooks/guard/guard.sh", "x\n")
        self.set_version("0.2.0")
        self.run_("check")
        self.run_("update")
        self.assertEqual(self.version(), "0.2.0")

    def test_the_date_of_a_version_that_somebody_raised(self):
        tool = self.repo / "scripts/helen.py"
        tool.write_text(re.sub(r'^VERSION_DATE = ".*"', 'VERSION_DATE = "2021-01-01"',
                               tool.read_text(), flags=re.M))
        self.commit()
        self.git("update-ref", "refs/remotes/origin/experimental", "HEAD")
        self.set_version("0.2.0")
        self.assertIn("helen: VERSION_DATE 2", self.run_("update"))
        self.assertNotIn('VERSION_DATE = "2021-01-01"', tool.read_text())
        self.assertEqual(self.version(), "0.2.0")
        self.assertEqual(self.run_("update"), "")

    def test_a_point_release(self):
        self.write("managed-files/actions/pins.toml", "[pins]\n[names]\n")
        self.assertIn("helen: version 0.1.10", self.run_("point"))
        self.assertEqual(self.version(), "0.1.10")
        self.assertNotIn('VERSION_DATE = "2021', (self.repo / "scripts/helen.py").read_text())
        self.commit()
        self.run_("check")

    def test_a_version_that_went_back(self):
        self.set_version("0.1.8")
        self.assertIn("went back from 0.1.9", self.run_("check", 1))

    def test_without_the_other_branch(self):
        self.git("update-ref", "-d", "refs/remotes/origin/experimental")
        self.assertIn("there is no branch origin/experimental here", self.run_("check", 1))


if __name__ == "__main__":
    unittest.main()
