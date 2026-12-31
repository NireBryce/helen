"""`helen.py sync --all`, against a throwaway helen and a throwaway repository."""
import datetime
import json

from tests.test_helen import git, write
from tests.test_hooks import HooksBase

CHECK = "#!/usr/bin/env python3\n#: about: a check\n#: path: .agents/checks/look.py\n"
TABLES = ('[hooks]\nscripts = ["guard"]\n[rules]\ntopics = ["nix"]\n'
          '[checks]\nnames = ["look"]\n')


class SyncAllTest(HooksBase):
    def setUp(self):
        super().setUp()
        write(self.source / "managed-files/checks/look.py", CHECK)
        self.commit("a check")
        self.table(TABLES)

    def newest(self):
        write(self.source / "managed-files/checks/look.py", CHECK + "# newer\n")
        write(self.source / "managed-files/rules/nix.md",
              (self.source / "managed-files/rules/nix.md").read_text() + "Newer.\n")
        return self.commit("newer")

    def lock(self, name):
        return json.loads((self.folder / name).read_text())["commit"]

    def test_it_writes_every_kind(self):
        said = self.ok("sync", "--all")
        for place in (".agents/hooks/guard.sh", ".claude/rules/helen/nix.md",
                      ".agents/checks/look.py", ".helen/helen.py"):
            self.assertTrue((self.repo / place).is_file(), place)
        self.assertIn("== checks", said)
        # There is no table for these two.
        self.assertNotIn("== templates", said)
        self.assertFalse((self.folder / "templates-lock.json").exists())
        self.ok("check")

    def test_update_moves_every_lock(self):
        self.ok("sync", "--all")
        newest = self.newest()
        self.ok("sync", "--all")
        self.assertNotEqual(self.lock("checks-lock.json"), newest)
        self.ok("sync", "--all", "--update")
        for name in ("lock.json", "hooks-lock.json", "rules-lock.json", "checks-lock.json"):
            self.assertEqual(self.lock(name), newest, name)
        self.assertIn("newer", (self.repo / ".agents/checks/look.py").read_text())

    def test_the_date_says_when_it_was_compared_with_the_newest(self):
        self.ok("sync", "--all")
        names = ("lock.json", "hooks-lock.json", "rules-lock.json", "checks-lock.json")

        def dates():
            return {json.loads((self.folder / name).read_text()).get("updated")
                    for name in names}
        today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        self.assertEqual(dates(), {today})
        for name in names:
            path = self.folder / name
            path.write_text(path.read_text().replace(today, "2026-01-05"))
        # The commit in the lock says nothing about what is newer.
        self.ok("sync", "--all")
        self.assertEqual(dates(), {"2026-01-05"})
        # Nothing is newer, and that is known now.
        self.ok("sync", "--all", "--update")
        self.assertEqual(dates(), {today})
        self.ok("check")

    def test_without_the_option_only_the_skills(self):
        self.ok("sync")
        self.assertFalse((self.repo / ".agents/checks").exists())

    def test_a_kind_that_refuses_does_not_stop_the_others(self):
        write(self.repo / ".agents/hooks/guard.sh", "mine\n")
        self.save()
        result = self.run_("sync", "--all")
        said = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, said)
        self.assertIn("not synced: hooks", said)
        self.assertIn("Run hooks compare", said)
        self.assertEqual((self.repo / ".agents/hooks/guard.sh").read_text(), "mine\n")
        self.assertTrue((self.repo / ".agents/checks/look.py").is_file())

    def test_skills_that_refuse_stop_it(self):
        self.ok("sync", "--all")
        self.newest()
        write(self.folder / "helen.py", "edited\n")
        self.fails("refusing to overwrite", "sync", "--all", "--update")
        self.assertNotIn("newer", (self.repo / ".agents/checks/look.py").read_text())

    def test_a_kind_that_only_the_newer_helen_has(self):
        """The copy in the repository is older than the helen that it copies from."""
        self.ok("sync", "--all")
        tool = self.source / "scripts/helen.py"
        old = tool.read_text()
        kind = 'Kind("checks", "names", "check", "checks", CHECKS + "/{name}.py", find_checks)'
        self.assertEqual(old.count(kind), 1)
        write(tool, old.replace(kind, kind + ',\n    Kind("extras", "list", "extra", '
                                '"extras", ".agents/extras/{name}.txt", find_checks)'))
        write(self.source / "extras/thing.txt", "#: about: a thing\ntext\n")
        self.commit("another kind")
        self.table(TABLES + '[extras]\nlist = ["thing"]\n')
        self.ok("sync", "--all", "--update", tool=self.folder / "helen.py")
        self.assertTrue((self.repo / ".agents/extras/thing.txt").is_file())
        self.assertFalse(list(self.folder.rglob("__pycache__")))

    def test_a_helen_from_before_the_other_kinds(self):
        tool = self.source / "scripts/helen.py"
        write(tool, tool.read_text().replace("KINDS", "OLD_NAME"))
        self.commit("without them")
        self.fails("has no other kinds of files", "sync", "--all")

    def test_a_table_that_is_not_one(self):
        config = self.folder / "config.toml"
        lists, _, _ = config.read_text().partition("[hooks]")
        write(config, lists + "checks = 3\n")
        for command in (("sync", "--all"), ("check",)):
            with self.subTest(command):
                self.fails("[checks]", *command)

    def test_a_line_ends_only_at_a_newline(self):
        text = CHECK + 'PAGE = "one\x0ctwo\u2028three"\n'
        write(self.source / "managed-files/checks/look.py", text)
        self.commit("other separators")
        self.ok("checks", "sync")
        self.assertIn('PAGE = "one\x0ctwo\u2028three"\n',
                      (self.repo / ".agents/checks/look.py").read_text())

    def test_from_a_checkout_with_changes(self):
        write(self.source / "managed-files/checks/look.py", CHECK + "# changed\n")
        said = self.ok("checks", "sync", "--from", str(self.source))
        self.assertIn("synced 1 check(s) from uncommitted edits", said)

    def test_from_is_not_for_a_table_with_another_source(self):
        """The checkout is one of helen, and this table copies from a list of its own."""
        write(self.repo / "mine.txt", "#: path: notes/mine.txt\ntext\n")
        write(self.repo / "own.toml", '[names]\nmine = "mine.txt"\n')
        self.table('[rules]\ntopics = ["nix"]\n[checks]\nsource = "own.toml"\n'
                   'names = ["mine"]\n')
        self.ok("sync", "--all", "--from", str(self.source))
        self.assertTrue((self.repo / "notes/mine.txt").is_file())
        self.assertTrue((self.repo / ".claude/rules/helen/nix.md").is_file())

    def test_from_a_checkout(self):
        self.ok("sync", "--all", "--from", str(self.source))
        self.assertEqual(self.lock("checks-lock.json"), git(self.source, "rev-parse", "HEAD"))
