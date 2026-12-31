"""Functions that several scripts hold a copy of are the same in each.

A skill is copied into a repository by itself, so its scripts cannot import from
another skill's. The same holds for a hook. Each function in SHARED is therefore
written out in every script that needs it, together with the module-level names that
it uses.
"""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "plugins/agent-workflow/skills"
DOCS = ROOT / "plugins/docs-hygiene/skills"
SHIP = SKILLS / "ship/scripts/ship.py"
READ_HANDOFF = SKILLS / "handoff/scripts/read_handoff.py"
STOP_HOOKS = [ROOT / "managed-files/hooks/choices-reminder/choices-reminder-stop.py",
              ROOT / "managed-files/hooks/remote-path/remote-path-stop.py"]
SHARED = {"visible": [SHIP, READ_HANDOFF,
                      SKILLS / "investigate-bug/scripts/find_records.py",
                      SKILLS / "propose-issue/scripts/find_issues.py"],
          "quoted": [SHIP, READ_HANDOFF],
          "read_table": [SHIP, SKILLS / "handoff/scripts/check_handoff.py",
                         SKILLS / "propose-issue/scripts/check_draft.py",
                         SKILLS / "repo-status/scripts/repo_status.py",
                         SKILLS / "use-a-worktree/scripts/worktree.py",
                         ROOT / "plugins/nix-flakes/skills/new-flake-input/scripts/"
                                "lock_changes.py",
                         DOCS / "docs-audit-all/scripts/docscope.py",
                         DOCS / "wiki-concepts/scripts/concepts.py",
                         DOCS / "wiki-history-sweep/scripts/history_candidates.py"],
          "reason": [SHIP, SKILLS / "investigate-bug/scripts/find_records.py"],
          "load_entries": STOP_HOOKS,
          "last_turn": STOP_HOOKS,
          "INLINE_CODE": [SHIP, SKILLS / "propose-issue/scripts/check_draft.py"]}


def source_of(path):
    """The text of a script. In a hook, a setting such as `@changing-commands@` can be a
    whole value, which is no Python until `helen.py` has filled it in."""
    return re.sub(r"(?m)= @[a-z-]+@$", "= None", path.read_text())


def definitions(source):
    """{module-level name: the text of every statement that binds it}"""
    found = {}
    for statement in ast.parse(source).body:
        if isinstance(statement, (ast.FunctionDef, ast.ClassDef)):
            names = [statement.name]
        elif isinstance(statement, (ast.Import, ast.ImportFrom)):
            names = [alias.asname or alias.name for alias in statement.names]
        else:
            names = [node.id for node in ast.walk(statement)
                     if isinstance(node, ast.Name)
                     and isinstance(node.ctx, ast.Store)]
        for name in names:
            found.setdefault(name, []).append(
                f"import {name}"
                if isinstance(statement, (ast.Import, ast.ImportFrom))
                else ast.get_source_segment(source, statement))
    return found


def copy_of(function, source):
    """The function and every module-level name it uses, directly or through
    another one, as {name: text}. Empty when the script does not define it."""
    known, copied, wanted = definitions(source), {}, [function]
    while wanted:
        name = wanted.pop()
        if name in known and name not in copied:
            copied[name] = known[name]
            wanted += [node.id for text in known[name]
                       for node in ast.walk(ast.parse(text))
                       if isinstance(node, ast.Name)]
    return copied


class CopiesTest(unittest.TestCase):
    maxDiff = None

    def test_the_copies_are_the_same(self):
        for function, paths in SHARED.items():
            first = copy_of(function, source_of(paths[0]))
            self.assertIn(function, first)
            for path in paths[1:]:
                with self.subTest(function=function, path=path):
                    self.assertEqual(copy_of(function, source_of(path)), first)

    def test_every_script_that_has_a_copy_is_listed(self):
        for function, paths in SHARED.items():
            holders = [path for path
                       in [*ROOT.glob("plugins/*/skills/*/scripts/*.py"),
                           *ROOT.glob("managed-files/hooks/*/*.py")]
                       if copy_of(function, source_of(path))]
            self.assertEqual(sorted(holders), sorted(paths))

    def test_a_difference_in_any_part_is_found(self):
        source = SHARED["visible"][0].read_text()
        copied = copy_of("visible", source)
        self.assertEqual(sorted(copied), [
            "BLANKS", "HIDDEN_CATEGORIES", "MARKS_IN_A_ROW", "TERMINAL_CODE",
            "re", "unicodedata", "visible"])
        for old, new in (('"NFKC"', '"NFC"'),
                         ("MARKS_IN_A_ROW = 2", "MARKS_IN_A_ROW = 3"),
                         ("0xFFA0}", "0xFFA1}"),
                         ('"Cf", ', ""),
                         (r"|\x1b[@-Z\\-_]", ""),
                         ("class ApiError", "MARKS_IN_A_ROW = 3\n\n\nclass ApiError")):
            with self.subTest(old=old):
                self.assertEqual(source.count(old), 1)
                self.assertNotEqual(
                    copy_of("visible", source.replace(old, new)), copied)


if __name__ == "__main__":
    unittest.main()
