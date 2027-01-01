"""new-flake-input's lock_changes.py, on lock files built here in throwaway
repositories. The shape of each lock file is what Nix 2.34 wrote on 2026-12-24
for local flakes with the same inputs."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / ".agents/skills/new-flake-input"
          / "scripts/lock_changes.py")
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.environ["GIT_CONFIG_GLOBAL"], GIT_CONFIG_NOSYSTEM="1",
           GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")


def node(rev, **inputs):
    locked = {"type": "github", "rev": rev * 40, "lastModified": 1}
    return {"locked": locked, **({"inputs": inputs} if inputs else {})}


def lock(**nodes):
    root = nodes.pop("root")
    return json.dumps({"nodes": {"root": {"inputs": root}, **nodes},
                       "root": "root", "version": 7})


BEFORE = lock(root={"nixpkgs": "nixpkgs", "other": "other"},
              nixpkgs=node("a"), other=node("b"))
WITH_TOOL = {"nixpkgs": "nixpkgs", "other": "other", "tool": "tool"}


class LockChangesTest(unittest.TestCase):
    flake = "."

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(os.path.realpath(temporary.name)) / "repo"
        (self.repo / self.flake).mkdir(parents=True)
        self.git("init", "-q")
        self.write(BEFORE)
        self.git("add", ".")
        self.git("commit", "-qm", "lock")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=ENV, check=True,
                       capture_output=True)

    def write(self, text):
        (self.repo / self.flake / "flake.lock").write_text(text)

    def run_(self, *args, env=ENV):
        return subprocess.run(["python3", str(SCRIPT), "--repo",
                               str(self.repo), *args], env=env,
                              capture_output=True, text=True)

    def expect(self, code, text, *args, **kwargs):
        result = self.run_(*args, **kwargs)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        self.assertIn(text, output)
        return output

    def test_an_added_input_that_follows(self):
        self.write(lock(root=WITH_TOOL, nixpkgs=node("a"), other=node("b"),
                        tool=node("c", nixpkgs=["nixpkgs"])))
        output = self.expect(0, "ok: only tool changed", "tool")
        self.assertIn("added   tool  none -> cccccccccccc", output)
        self.assertIn("tool/nixpkgs  none -> follows nixpkgs", output)

    def test_a_second_nixpkgs_fails_unless_allowed(self):
        self.write(lock(root=WITH_TOOL, nixpkgs=node("a"), other=node("b"),
                        tool=node("c", nixpkgs="nixpkgs_2"),
                        nixpkgs_2=node("d")))
        self.expect(1, "tool/nixpkgs is a second copy of nixpkgs; set "
                       "inputs.tool.inputs.nixpkgs.follows", "tool")
        self.expect(0, "ok: only tool changed", "tool", "--allow-copy",
                    "nixpkgs")

    def test_another_input_moving_fails(self):
        self.write(lock(root=WITH_TOOL, nixpkgs=node("a"), other=node("e"),
                        tool=node("c")))
        output = self.expect(1, "other moved too; lock only tool", "tool")
        self.assertIn("moved   other  bbbbbbbbbbbb -> eeeeeeeeeeee", output)

    def test_a_bump_and_one_that_changed_nothing(self):
        self.expect(1, "other did not change", "other")
        self.write(lock(root={"nixpkgs": "nixpkgs", "other": "other"},
                        nixpkgs=node("a"), other=node("e")))
        self.expect(0, "ok: only other changed", "other")

    def test_an_input_whose_name_starts_the_same_is_another_input(self):
        self.write(lock(root={**WITH_TOOL, "tool-two": "two"},
                        nixpkgs=node("a"), other=node("b"), tool=node("c"),
                        two=node("d")))
        self.expect(1, "tool-two added too", "tool")

    def test_from_compares_with_an_older_commit(self):
        self.write(lock(root=WITH_TOOL, nixpkgs=node("a"), other=node("b"),
                        tool=node("c")))
        self.git("add", ".")
        self.git("commit", "-qm", "tool")
        self.expect(1, "tool did not change", "tool")
        self.expect(0, "ok: only tool changed", "tool", "--from", "HEAD~1")

    def test_a_first_lock_file_has_everything_added(self):
        self.git("rm", "-q", "--cached",
                 str(Path(self.flake) / "flake.lock"))
        self.git("commit", "-qm", "no lock", "--allow-empty")
        self.expect(1, "nixpkgs added too", "other")

    def test_refusals(self):
        self.expect(1, "has no input absent", "absent")
        self.expect(1, "names no commit", "other", "--from", "nowhere")
        self.expect(1, "name the flake's directory", "other", "--flake", "no")
        self.write("{}")
        self.expect(1, "is not a flake lock file", "other")

    def test_inherited_git_dir_does_not_redirect_it(self):
        self.write(lock(root=WITH_TOOL, nixpkgs=node("a"), other=node("b"),
                        tool=node("c")))
        self.expect(0, "ok: only tool changed", "tool",
                    env=dict(ENV, GIT_DIR=str(ROOT / ".git")))


class FlakeInASubdirectoryTest(LockChangesTest):
    flake = "nix/flake"

    def setUp(self):
        super().setUp()
        config = self.repo / ".helen/config.toml"
        config.parent.mkdir()
        config.write_text('[new-flake-input]\nflake = "nix/flake"\n')

    def test_a_misspelled_setting_is_refused(self):
        (self.repo / ".helen/config.toml").write_text(
            '[new-flake-input]\nflak = "nix/flake"\n')
        self.expect(1, "takes only flake", "other")


if __name__ == "__main__":
    unittest.main()
