"""move-skill-to-helen's step_refs.py."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / ".agents/skills/move-skill-to-helen/scripts/step_refs.py"


class StepRefsTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(os.path.realpath(temporary.name))
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)

    def refs(self, files, skill="land", **env):
        for name, text in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        return subprocess.run(["python3", str(SCRIPT), "--repo",
                               str(self.repo), skill], capture_output=True,
                              text=True, env=dict(os.environ, **env))

    def test_each_way_of_writing_it(self):
        for text in ("see skill `land`, step 0", "(the land skill's step 0)",
                     "- `land`: the gate; its step 0 is first",
                     "the Land skill's step-0 tool", "step 2 of `land`",
                     "`land` (steps 3-4)", "skill `land`\n\nas step 0 says",
                     "# (skill land step\n# 0, which"):
            with self.subTest(text=text):
                result = self.refs({"notes.md": text})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.count("notes.md:"), 1)

    def test_what_is_not_a_citation(self):
        for text in ("the landing takes 3 steps", "step 1 of `other`",
                     "skill `land-all` step 2", "skill `land`\n\n\nstep 2",
                     "skill `land` takes one step"):
            with self.subTest(text=text):
                result = self.refs({"notes.md": text})
                self.assertEqual(result.returncode, 1, result.stdout)

    def test_which_files(self):
        text = "`land` step 1\n"
        result = self.refs({
            ".agents/skills/land/SKILL.md": text,
            ".helen/skills/remote/land/SKILL.md": text,
            ".helen/skills/compiled/land/SKILL.md": text,
            ".helen/skills/extensions/land.md": "## Step 4: the body\n",
            ".agents/skills/other/SKILL.md": text, "a dir/build.yml": text})
        self.assertEqual(sorted(line.split(": ")[0] for line
                                in result.stdout.splitlines()),
                         [".agents/skills/other/SKILL.md:1",
                          ".helen/skills/extensions/land.md:1",
                          "a dir/build.yml:1"])

    def test_inherited_git_dir_does_not_redirect_it(self):
        result = self.refs({"notes.md": "`land` step 1"})
        self.assertEqual(result.returncode, 0)
        result = subprocess.run(
            ["python3", str(SCRIPT), "--repo", str(self.repo), "land"],
            capture_output=True, text=True,
            env=dict(os.environ, GIT_DIR=str(ROOT / ".git")))
        self.assertIn("notes.md:1", result.stdout)


if __name__ == "__main__":
    unittest.main()
