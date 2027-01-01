"""docs-audit-all's doc_drift.py and doc_partition.py."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / ".agents/skills/docs-audit-all/scripts"


def load(name):
    """One of the scripts, which import docscope.py from beside them."""
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(SCRIPTS))


doc_drift, doc_partition = load("doc_drift"), load("doc_partition")

ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.environ["GIT_CONFIG_GLOBAL"], GIT_CONFIG_NOSYSTEM="1",
           GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")


def git(cwd, *args, date=None):
    env = dict(ENV)
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = f"{date}T12:00:00"
    subprocess.run(["git", "-C", str(cwd), *args], check=True, env=env,
                   capture_output=True)


def write(root, rel, text):
    file_path = Path(root) / rel
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(text)


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.r = Path(self.tmp.name)
        git(self.r, "init", "-q")
        write(self.r, "src/a/one.nix", "1\n")
        write(self.r, "src/a/two.nix", "1\n")
        write(self.r, "wiki/hot.md", "# hot\n\n_Last modified: 2026-01-10_\n\nSee `src/a/one.nix`.\n")
        write(self.r, "wiki/cold.md", "# cold\n\n_Last modified: 2026-01-10_\n\nSee `src/a/two.nix`, `gone/old.nix`.\n")
        write(self.r, "wiki/cold-for-agents.md", "cold terse\n")
        write(self.r, "wiki/cold-history.md", "cold old\n")
        write(self.r, "wiki/homelab/x.md", "x words here\n")
        write(self.r, ".agents/rules/r.md", '---\npaths:\n  - "**/*.nix"\n---\nSee [one](../../src/a/one.nix).\n')
        write(self.r, ".agents/skills/s/SKILL.md", "---\nname: s\n---\nbody\n")
        write(self.r, "AGENTS.md", "agents\n")
        (self.r / "wiki/README.md").symlink_to("hot.md")
        git(self.r, "add", "-A")
        git(self.r, "commit", "-qm", "init", date="2026-01-01")
        write(self.r, "src/a/one.nix", "2\n")
        git(self.r, "commit", "-qam", "change one", date="2026-02-01")

    def tearDown(self):
        self.tmp.cleanup()

    def result(self, script, *args, repo=None, **env):
        return subprocess.run(["python3", str(SCRIPTS / script), "--repo",
                               str(repo or self.r), *args], text=True,
                              capture_output=True, env={**ENV, **env})

    def run_(self, *args, **more):
        result = self.result(*args, **more)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout


class Drift(Fixture):
    def test_changed_cited_file_ranks_first(self):
        rows = doc_drift.rank(self.r)
        names = [result["doc"] for result in rows]
        hot, cold = rows[names.index("wiki/hot.md")], rows[names.index("wiki/cold.md")]
        self.assertEqual((hot["commits"], cold["commits"]), (1, 0))
        self.assertLess(names.index("wiki/hot.md"), names.index("wiki/cold.md"))
        self.assertEqual(hot["top"], [("src/a/one.nix", 1)])

    def test_missing_path_skipped_and_symlink_not_listed(self):
        rows = {result["doc"]: result for result in doc_drift.rank(self.r)}
        self.assertEqual(rows["wiki/cold.md"]["cited"], 1)  # gone/old.nix skipped
        self.assertNotIn("wiki/README.md", rows)

    def test_commit_on_doc_date_not_counted_and_git_date_fallback(self):
        rows = {result["doc"]: result for result in doc_drift.rank(self.r)}
        self.assertEqual(rows[".agents/rules/r.md"]["src"], "git")
        self.assertEqual(rows[".agents/rules/r.md"]["date"], "2026-01-01")
        self.assertEqual(rows[".agents/rules/r.md"]["commits"], 1)  # link target resolved

    def test_a_file_that_many_docs_cite_counts_for_less(self):
        rows = {row["doc"]: row for row in doc_drift.rank(self.r)}
        # Two docs cite one.nix, wiki/hot.md and the rule.
        self.assertEqual(rows["wiki/hot.md"]["score"], 0.5)
        write(self.r, "src/a/two.nix", "2\n")
        git(self.r, "commit", "-qam", "change two", date="2026-02-02")
        for day in (3, 4, 5):
            write(self.r, "src/a/one.nix", f"{day}\n")
            git(self.r, "commit", "-qam", "change one", date=f"2026-02-0{day}")
        first, second = doc_drift.rank(self.r)[:2]
        self.assertEqual((first["doc"], first["score"], first["commits"]),
                         ("wiki/cold.md", 1, 1))
        self.assertEqual((second["score"], second["commits"]), (0.5, 4))

    def test_a_commit_that_changed_the_doc_too_does_not_count(self):
        write(self.r, "src/a/two.nix", "2\n")
        write(self.r, "wiki/cold.md", "_Last modified: 2026-01-10_\n\nNew: `src/a/two.nix`.\n")
        git(self.r, "commit", "-qam", "both", date="2026-02-02")
        rows = {row["doc"]: row for row in doc_drift.rank(self.r)}
        self.assertEqual(rows["wiki/cold.md"]["score"], 0)

    def test_a_folder_counts_only_for_a_doc_that_cites_no_file(self):
        write(self.r, "wiki/folder.md", "_Last modified: 2026-01-10_\n\nSee `src/a/`.\n")
        write(self.r, "wiki/both.md",
              "_Last modified: 2026-01-10_\n\nSee `src/a/` and `src/a/two.nix`.\n")
        git(self.r, "add", "-A")
        git(self.r, "commit", "-qm", "folder", date="2026-01-11")
        rows = {row["doc"]: row for row in doc_drift.rank(self.r)}
        # one.nix, in the folder, changed after both docs. Both cite the folder.
        self.assertEqual((rows["wiki/folder.md"]["score"], rows["wiki/folder.md"]["top"]),
                         (0.5, [("src/a", 1)]))
        self.assertEqual((rows["wiki/both.md"]["score"], rows["wiki/both.md"]["cited"]),
                         (0, 1))

    def test_a_doc_that_changes_in_a_folder_does_not_count(self):
        write(self.r, "src/b/notes.md", "1\n")
        write(self.r, "src/b/code.nix", "1\n")
        write(self.r, "wiki/folder.md", "_Last modified: 2026-01-10_\n\nSee `src/b/`.\n")
        git(self.r, "add", "-A")
        git(self.r, "commit", "-qm", "folder", date="2026-01-10")
        write(self.r, "src/b/notes.md", "2\n")
        git(self.r, "commit", "-qam", "notes", date="2026-02-02")
        rows = {row["doc"]: row for row in doc_drift.rank(self.r)}
        self.assertEqual(rows["wiki/folder.md"]["score"], 0)

    def test_a_path_that_starts_like_the_mark_of_a_commit(self):
        write(self.r, "@types/app/one.d.ts", "1\n")
        write(self.r, "wiki/types.md",
              "_Last modified: 2026-01-10_\n\nSee `@types/app/one.d.ts`.\n")
        git(self.r, "add", "-A")
        git(self.r, "commit", "-qm", "types", date="2026-01-11")
        write(self.r, "@types/app/one.d.ts", "2\n")
        git(self.r, "commit", "-qam", "change it", date="2026-02-02")
        rows = {row["doc"]: row for row in doc_drift.rank(self.r)}
        self.assertEqual(rows["wiki/types.md"]["top"],
                         [("@types/app/one.d.ts", 1)])

    def test_a_path_that_git_would_quote(self):
        write(self.r, "src/\u00fc/one.nix", "1\n")
        write(self.r, "wiki/letters.md",
              "_Last modified: 2026-01-10_\n\nSee `src/\u00fc/one.nix`.\n")
        git(self.r, "add", "-A")
        git(self.r, "commit", "-qm", "letters", date="2026-01-11")
        write(self.r, "src/\u00fc/one.nix", "2\n")
        git(self.r, "commit", "-qam", "change it", date="2026-02-02")
        rows = {row["doc"]: row for row in doc_drift.rank(self.r)}
        self.assertEqual(rows["wiki/letters.md"]["top"], [("src/\u00fc/one.nix", 1)])

    def test_cli_exits_zero(self):
        said = self.run_("doc_drift.py", "--top", "2")
        self.assertIn("wiki/hot.md  [src/a/one.nix (1)]", said)
        self.assertIn("2 of 8 docs", said)

    def test_json_has_every_doc(self):
        rows = json.loads(self.run_("doc_drift.py", "--json", "--top", "1"))
        self.assertEqual([row["doc"] for row in rows],
                         [row["doc"] for row in doc_drift.rank(self.r)])
        self.assertGreater(len(rows), 1)


class Partition(Fixture):
    def test_every_doc_once_and_units_together(self):
        docs, us, groups = doc_partition.partition(self.r, 3)
        self.assertEqual(doc_partition.verify(docs, groups, us), [])
        where = {file_name: group_index for group_index, group in enumerate(groups) for file_name in group["files"]}
        self.assertEqual(len({where["wiki/cold.md"], where["wiki/cold-for-agents.md"],
                              where["wiki/cold-history.md"]}), 1)
        self.assertEqual(where["wiki/README.md"], where["wiki/hot.md"])

    def test_a_link_to_a_page_in_another_folder(self):
        (self.r / "wiki/homelab/agents.md").symlink_to("../../AGENTS.md")
        git(self.r, "add", "-A")
        unit, = [unit["files"] for unit in doc_partition.partition(self.r, 3)[1]
                 if "AGENTS.md" in unit["files"]]
        self.assertEqual(unit, ["AGENTS.md", "wiki/homelab/agents.md"])

    def test_selfcheck_catches_dropped_and_duplicated(self):
        docs, us, groups = doc_partition.partition(self.r, 3)
        victim = next(group for group in groups if "AGENTS.md" in group["files"])
        victim["files"].remove("AGENTS.md")
        self.assertTrue(any("AGENTS.md: unassigned" in problem
                            for problem in doc_partition.verify(docs, groups, us)))
        victim["files"].append("AGENTS.md")
        other = next(group for group in groups if group is not victim)
        other["files"].append("AGENTS.md")
        self.assertTrue(any("assigned twice" in problem
                            for problem in doc_partition.verify(docs, groups, us)))

    def test_cli_ok_exit_zero(self):
        said = self.run_("doc_partition.py", "--agents", "2")
        self.assertIn("9 docs", said)
        self.assertIn("2 groups; self-check ok", said)
        self.assertEqual(self.result("doc_partition.py", "--agents", "0")
                         .returncode, 2)


class Scope(Fixture):
    def docs(self):
        return doc_partition.docscope.docs(self.r)

    def test_a_shared_skill_is_left_out_and_its_extension_is_not(self):
        write(self.r, ".helen/skills/remote/shared/SKILL.md", "copy\n")
        write(self.r, ".helen/skills/extensions/shared.md", "ours\n")
        (self.r / ".agents/skills/shared").symlink_to(
            "../../.helen/skills/remote/shared")
        for step in ("new", "added"):
            with self.subTest(step=step):
                found = self.docs()
                self.assertIn(".helen/skills/extensions/shared.md", found)
                self.assertIn(".agents/skills/s/SKILL.md", found)
                self.assertFalse([name for name in found if "shared/" in name])
            git(self.r, "add", "-A")

    def test_ignored_deleted_and_other_files_are_left_out(self):
        write(self.r, ".gitignore", "wiki/draft.md\n")
        write(self.r, "wiki/draft.md", "x\n")
        write(self.r, "src/a/notes.md", "x\n")
        (self.r / "wiki/cold.md").unlink()
        found = self.docs()
        for name in ("wiki/draft.md", "src/a/notes.md", "wiki/cold.md"):
            self.assertNotIn(name, found)

    def test_the_settings(self):
        write(self.r, ".helen/config.toml",
              '[docs-audit-all]\ndocs = ["src/*/*.md"]\n')
        write(self.r, "src/a/notes.md", "x\n")
        write(self.r, "src/a/deep/more.md", "x\n")
        self.assertEqual(self.docs(), ["src/a/notes.md"])
        for text, message in (('files = []', "takes only"),
                              ('docs = "x"', "wrong type")):
            write(self.r, ".helen/config.toml", f"[docs-audit-all]\n{text}\n")
            result = self.result("doc_partition.py")
            self.assertEqual(result.returncode, 1)
            self.assertIn(message, result.stderr)

    def test_a_rule_goes_with_its_area(self):
        self.assertEqual(doc_partition.area(self.r, ".agents/rules/r.md", []),
                         "rule:r")
        self.assertEqual(doc_partition.area(self.r, ".agents/rules/r.md",
                                            ["py", "nix"]), "nix")
        self.assertEqual(doc_partition.area(self.r, "wiki/homelab/x.md", []),
                         "homelab")

    def test_from_a_directory_inside_and_with_a_hooks_git_dir(self):
        said = self.run_("doc_partition.py", repo=self.r / "src/a",
                         GIT_DIR=str(ROOT / ".git"))
        self.assertIn("9 docs", said)
        with tempfile.TemporaryDirectory() as outside:
            self.assertIn("not in a git working tree",
                          self.result("doc_drift.py", repo=outside).stderr)

    def test_it_writes_nothing_beside_itself(self):
        before = sorted(SCRIPTS.iterdir())
        self.run_("doc_partition.py")
        self.assertEqual(sorted(SCRIPTS.iterdir()), before)


if __name__ == "__main__":
    unittest.main()
