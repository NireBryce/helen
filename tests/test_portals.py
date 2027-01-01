"""`helen.py portals`, against a throwaway helen and throwaway repositories, and the shared
portals in managed-files/portals/."""
import json
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

from tests.test_docs import HELEN, load
from tests.test_helen import ENV, Base, git, write

ROOT = Path(__file__).resolve().parent.parent
STYLE = """\
#: about: how to write
#: branch = "main"
## Style

Work lands on @branch@.

<!-- block:style.dates -->
- Write absolute dates in every page of the docs.
<!-- /block:style.dates -->
<!-- block:style.names -->
- Name variables for what they hold, in any language.
<!-- /block:style.names -->
"""
DATES = "- Write absolute dates in every page of the docs.\n"
OWN_DATES = "- Write absolute dates as day, month and year here.\n"
ABOUT = "# Mine\n\nRun `make test` first.\n"


class PortalsBase(Base):
    def setUp(self):
        super().setUp()
        write(self.source / "managed-files/portals/style.md", STYLE)
        self.commit_on("2026-01-10", self.source)
        self.table('agents = ["about", "style"]\n')
        self.local("about", ABOUT)

    def commit_on(self, day, repo):
        git(repo, "add", "-A")
        stamp = f"{day}T12:00:00Z"
        subprocess.run(["git", "commit", "-qm", f"change of {day}"], cwd=repo, check=True,
                       env={**ENV, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp})

    def table(self, text):
        write(self.folder / "config.toml",
              f'skills = []\nsource = "{self.source}"\n[portals]\n{text}')

    def local(self, name, text):
        write(self.folder / f"portals/local/{name}.md", text)

    def path(self, name):
        return self.folder / f"portals/local/{name}.md"

    def agents(self):
        return (self.repo / "AGENTS.md").read_text()

    def lock(self):
        return json.loads((self.folder / "portals-lock.json").read_text())

    def sync(self, *args):
        return self.ok("portals", "sync", *args)

    def check(self):
        return self.ok("portals", "check")

    def replaced(self):
        """A repository with its own version of one rule."""
        self.local("style.dates", OWN_DATES)
        self.sync()
        self.commit_on("2026-02-01", self.repo)

    def change_style(self, old, new, day="2026-03-01"):
        text = (self.source / "managed-files/portals/style.md").read_text()
        self.assertIn(old, text)
        write(self.source / "managed-files/portals/style.md", text.replace(old, new))
        self.commit_on(day, self.source)


class CompileTest(PortalsBase):
    def test_one_file_from_both_kinds(self):
        self.sync()
        text = self.agents()
        self.assertIn('<!-- block:about source=".helen/portals/local/about.md" -->\n\n'
                      "# Mine\n", text)
        self.assertIn('<!-- block:style source=".helen/portals/shared/style.md" -->\n\n'
                      "## Style\n\nWork lands on main.\n", text)
        self.assertLess(text.index("# Mine"), text.index("## Style"))
        self.assertNotIn("block:style.dates", text)
        self.assertNotIn("#:", text)
        self.assertEqual((self.folder / "portals/shared/style.md").read_text(), STYLE)
        self.assertIn("ok: 2 portal(s)", self.check())
        self.assertEqual(self.lock()["format"], 1)
        # A second sync has nothing to write.
        self.assertNotIn("wrote", self.sync())

    def test_the_changes_that_a_repository_makes(self):
        self.table('agents = ["about", "style"]\n[portals.style]\nbranch = "trunk"\n'
                   'drop = ["names"]\nafter = { dates = ["zone"] }\n')
        self.local("style.dates", OWN_DATES)
        self.local("zone", "- Use UTC.\n")
        self.sync()
        text = self.agents()
        self.assertIn("Work lands on trunk.", text)
        self.assertNotIn("Name variables", text)
        self.assertNotIn(DATES, text)
        self.assertIn(
            '<!-- block:style.dates source=".helen/portals/local/style.dates.md" -->\n'
            + OWN_DATES + "<!-- /block:style.dates -->\n"
            '<!-- block:zone source=".helen/portals/local/zone.md" -->\n'
            "- Use UTC.\n<!-- /block:zone -->\n", text)
        # A repository that writes its own rule on purpose has decided already.
        self.assertNotIn("REVIEW", self.check())

    def test_names_that_lead_to_nothing_are_refused(self):
        for table, extra, message in (
                ('agents = ["gone"]\n', {}, "there is no portal named gone"),
                ('agents = ["style"]\n', {}, "about.md is in no file"),
                ('agents = ["about", "style"]\n', {"style.gone": "x\n"},
                 "helen has no such rule"),
                ('agents = ["about", "style"]\n[portals.style]\ndrop = ["gone"]\n', {},
                 "helen's portal has no rule gone. It has dates, names"),
                ('agents = ["about", "style"]\n[portals.style]\nafter = {dates = ["no"]}\n',
                 {}, "adds no, and there is no"),
                ('agents = ["about", "style"]\n[portals.style]\ndrop = "dates"\n', {},
                 'takes drop = ["rule"]'),
                ('agents = ["about", "style"]\n[portals.style]\ndrop = ["dates"]\n',
                 {"style.dates": "x\n"}, "drops dates, and"),
                ('agents = ["about", "style"]\n', {"style": "x\n", "style.dates": "x\n"},
                 "replaces the whole portal"),
                ('agents = ["about", "style"]\n', {"a b": "x\n"}, "is not a portal"),
                ('agents = ["about", "about", "style"]\n', {}, "portal about starts twice"),
                ('agents = ["about", "style"]\n[portals.about]\nx = "y"\n', {},
                 "is for a portal that helen does not have"),
                ('agents = ["about"]\nref = "main"\n', {}, "takes only agents, source")):
            with self.subTest(message=message):
                self.table(table)
                for name, text in extra.items():
                    self.local(name, text)
                self.fails(message, "portals", "sync")
                self.assertFalse((self.repo / "AGENTS.md").exists())
                for name in extra:
                    self.path(name).unlink()

    def test_claude_md(self):
        write(self.repo / "CLAUDE.md", "Other text.\n")
        self.fails("CLAUDE.md is not the same file as AGENTS.md", "portals", "sync")
        (self.repo / "CLAUDE.md").unlink()
        (self.repo / "CLAUDE.md").symlink_to("AGENTS.md")
        self.sync()
        self.assertTrue((self.repo / "CLAUDE.md").is_symlink())
        self.assertIn("# Mine", (self.repo / "CLAUDE.md").read_text())

    def test_a_link_out_of_the_repository_is_refused(self):
        write(self.tmp / "outside.md", "x\n")
        (self.repo / "AGENTS.md").symlink_to(self.tmp / "outside.md")
        self.fails("outside the repository", "portals", "sync")
        self.assertEqual((self.tmp / "outside.md").read_text(), "x\n")

    def test_an_empty_list_leaves_the_file_to_the_repository(self):
        self.sync()
        text = self.agents()
        self.table("agents = []\n")
        self.assertIn("helen does not write it any more", self.sync())
        self.assertEqual(self.agents(), text)
        self.assertFalse((self.folder / "portals/shared/style.md").exists())
        self.check()

    def test_sync_all_runs_it(self):
        self.assertIn("== portals", self.ok("sync", "--all"))
        self.assertIn("# Mine", self.agents())
        self.ok("check")


class CheckTest(PortalsBase):
    def setUp(self):
        super().setUp()
        self.sync()

    def edit(self, old, new):
        text = self.agents()
        self.assertIn(old, text)
        write(self.repo / "AGENTS.md", text.replace(old, new))

    def test_an_edit_to_the_compiled_file_names_the_file_to_edit(self):
        self.edit("Run `make test`", "Run `make check`")
        self.fails("portal about: edit .helen/portals/local/about.md", "check")
        self.fails("portal about: edit .helen/portals/local/about.md", "portals", "sync")
        self.sync("--force")
        self.assertIn("make test", self.agents())
        self.edit(DATES, "- Write dates.\n")
        self.fails("portal style: edit .helen/portals/local/style.md, or the portal in helen",
                   "portals", "check")

    def test_text_outside_every_portal(self):
        write(self.repo / "AGENTS.md", self.agents() + "\nMore.\n")
        self.fails("the edit is outside every portal", "portals", "check")

    def test_a_local_portal_that_changed_without_a_sync(self):
        self.local("about", ABOUT + "More.\n")
        self.fails("changed since the last sync: portal about", "check")
        self.sync()
        self.assertIn("More.", self.agents())
        self.check()

    def test_a_lock_file_from_a_newer_format(self):
        lock = self.lock()
        write(self.folder / "portals-lock.json", json.dumps({**lock, "format": 2}))
        self.fails("is from a newer helen", "portals", "check")

    def test_it_works_with_the_copy_and_without_helen(self):
        self.ok("sync")
        os.rename(self.source, self.tmp / "gone")
        result = self.run_("check", tool=self.folder / "helen.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class FindingsTest(PortalsBase):
    """The four cases in which helen does not choose between two texts."""

    def has(self, dates, day):
        """A file that was there before helen, with somebody's markers in it."""
        write(self.repo / "AGENTS.md",
              "# Mine\n\nAn old line.\n\n<!-- block:zone -->\n- Use UTC.\n"
              "<!-- /block:zone -->\n\n<!-- block:style.dates -->\n" + dates
              + "<!-- /block:style.dates -->\n")
        self.table('agents = ["about", "style", "zone"]\n')
        self.commit_on(day, self.repo)

    def adopt(self):
        said = self.ok("portals", "compare")
        return said, self.sync("--seen", re.search(r"--seen (\w+)", said)[1])

    def test_the_text_here_is_newer(self):
        self.has(OWN_DATES, "2026-02-01")
        self.fails("this changes what this repository has: AGENTS.md", "portals", "sync")
        said, synced = self.adopt()
        self.assertIn("  - An old line.\n", said)
        self.assertNotIn("  - - Use UTC.", said)
        for part in ("REVIEW  style.dates: the text here is newer than helen's",
                     'changed 2026-02-01 in', 'changed 2026-01-10 in',
                     "managed-files/portals/style.md, rule dates", "-" + OWN_DATES, "+" + DATES,
                     "helen.py portals decide style.dates <choice>", "skill sort-portals"):
            self.assertIn(part, said)
            self.assertIn(part, synced)
        self.assertEqual(self.path("style.dates").read_text(), OWN_DATES)
        self.assertEqual(self.path("zone").read_text(), "- Use UTC.\n")
        self.assertIn(OWN_DATES, self.agents())
        self.assertIn("Name variables", self.agents())
        # A finding is no problem, and every check shows it until somebody decides.
        self.ok("sync")
        self.assertIn("REVIEW  style.dates", self.ok("check"))
        self.assertIn("REVIEW  style.dates", self.sync())

    def test_the_same_day(self):
        self.has(OWN_DATES, "2026-01-10")
        self.assertIn("changed on the same day", self.adopt()[1])
        self.assertIn(OWN_DATES, self.agents())

    def test_a_shallow_clone_has_no_dates(self):
        self.has(OWN_DATES, "2025-01-01")
        write(self.repo / "other", "x\n")
        self.commit_on("2025-02-01", self.repo)
        whole = self.repo
        self.repo = self.tmp / "shallow"
        git(self.tmp, "clone", "-q", "--depth", "1", f"file://{whole}", str(self.repo))
        self.folder = self.repo / self.folder_name
        synced = self.adopt()[1]
        self.assertIn("nobody knows which text is newer", synced)
        self.assertIn("the clone is shallow", synced)
        self.assertIn(OWN_DATES, self.agents())

    def test_helens_text_is_newer(self):
        self.has(OWN_DATES, "2025-02-01")
        said, synced = self.adopt()
        self.assertIn("style.dates: helen's text is from 2026-01-10 and would replace the "
                      "one here, from 2025-02-01", said)
        self.assertNotIn("REVIEW", synced)
        self.assertIn(DATES, self.agents())
        self.assertFalse(self.path("style.dates").exists())

    def test_a_text_that_only_moved_keeps_its_day(self):
        """helen's portals come from other files, and a move is no newer text."""
        write(self.source / "OLD.md", DATES)
        git(self.source, "rm", "-q", "managed-files/portals/style.md")
        self.commit_on("2026-01-20", self.source)
        write(self.source / "managed-files/portals/style.md", STYLE)
        self.commit_on("2026-06-01", self.source)
        self.has(OWN_DATES, "2026-02-01")
        self.assertIn("the text here is newer than helen's", self.adopt()[1])

    def test_a_portal_without_rules_is_compared_as_a_whole(self):
        same = "## Style\n\nWork lands on main.\n\n" + DATES \
            + "- Name variables for what they hold, in any language.\n"
        write(self.repo / "AGENTS.md",
              f"<!-- block:style -->\n{same}<!-- /block:style -->\n")
        self.commit_on("2026-02-01", self.repo)
        self.assertNotIn("REVIEW", self.adopt()[1])
        self.assertFalse(self.path("style").exists())

    def test_uncommitted_text_is_not_replaced(self):
        self.has(OWN_DATES, "2026-02-01")
        write(self.repo / "AGENTS.md", self.agents() + "New.\n")
        key = re.search(r"--seen (\w+)", self.ok("portals", "compare"))[1]
        self.fails("the last commit does not hold it", "portals", "sync", "--seen", key)

    def test_helen_changed_a_rule_that_is_replaced(self):
        self.replaced()
        self.change_style(DATES, "- Write absolute dates, with the zone.\n")
        self.assertNotIn("REVIEW", self.sync())
        self.change_style("in any language", "always")
        said = self.sync("--update")
        self.assertIn("helen changed the text that this repository replaces", said)
        self.assertIn("+- Write absolute dates, with the zone.", said)
        self.assertIn(OWN_DATES, self.agents())
        # What the repository did not replace is up to date.
        self.assertIn("what they hold, always", self.agents())

    def test_helen_changed_a_rule_that_is_dropped(self):
        self.table('agents = ["about", "style"]\n[portals.style]\ndrop = ["dates"]\n')
        self.sync()
        self.change_style(DATES, "- Write absolute dates, with the zone.\n")
        self.assertIn("helen changed the text that this repository drops",
                      self.sync("--update"))
        self.assertNotIn("absolute dates", self.agents())
        self.fails("take it out of `drop`", "portals", "decide", "style.dates", "take-helen")
        self.ok("portals", "decide", "style.dates", "local")
        self.assertNotIn("REVIEW", self.check())

    def test_a_setting_is_no_change_of_helens(self):
        self.replaced()
        self.table('agents = ["about", "style"]\n[portals.style]\nbranch = "trunk"\n')
        self.assertNotIn("REVIEW", self.sync())


class ParagraphTest(PortalsBase):
    """A new wrapping is no new text."""

    def rewrap(self, text):
        return text.replace("dates as day", "dates\n  as day").replace(
            "dates in every", "dates\n  in every")

    def test_what_is_the_same(self):
        helen = load(HELEN)
        for one, other in (("a b c\n", "a\nb  c\n"), ("- a b\n- c\n", "- a\n  b\n- c\n"),
                           ("## A\ntext here\n", "## A\n\ntext\nhere\n")):
            with self.subTest(one=one):
                self.assertTrue(helen.same_words(one, other))
        for one, other in (("a b\n", "a c\n"), ("a\n\nb\n", "a b\n"), ("- a\n- b\n", "- a - b\n"),
                           ("- a\n  - b\n", "- a\n- b\n"), ("## A b\n", "## A\nb\n"),
                           ("```\na\nb\n```\n", "```\na b\n```\n"),
                           ("```\n  a\n```\n", "```\na\n```\n"), ("x\n\n    a\n    b\n", "x\n\n    a b\n")):
            with self.subTest(one=one):
                self.assertFalse(helen.same_words(one, other))

    def test_a_decision_survives_a_rewrap_here(self):
        self.replaced()
        self.change_style(DATES, "- Write absolute dates, with the zone.\n")
        self.sync("--update")
        self.ok("portals", "decide", "style.dates", "local")
        self.local("style.dates", self.rewrap(OWN_DATES))
        self.assertNotIn("REVIEW", self.sync())

    def test_a_rewrap_in_helen_opens_no_finding(self):
        self.replaced()
        self.change_style(DATES, self.rewrap(DATES))
        self.assertNotIn("REVIEW", self.sync("--update"))
        self.change_style("every", "each")
        self.assertIn("REVIEW  style.dates", self.sync("--update"))

    def test_a_lock_file_with_digests_of_lines(self):
        self.replaced()
        helen, lock = load(HELEN), self.lock()
        lock["rules"]["style.dates"].update(helen=helen.text_digest(DATES.rstrip()),
                                            here=helen.text_digest(OWN_DATES),
                                            decision="local")
        write(self.folder / "portals-lock.json", json.dumps(lock))
        self.assertNotIn("REVIEW", self.sync())

    def test_a_rewrapped_copy_of_helens_text_is_not_needed(self):
        self.local("style.dates", self.rewrap(DATES))
        self.assertIn("is the same as helen's text now", self.sync())


class MovedNameTest(PortalsBase):
    """helen gave the name of a rule to another text."""

    def finding_open_on_both(self):
        self.local("style.dates", OWN_DATES)
        self.local("style.names", "- Own names.\n")
        self.sync()
        self.commit_on("2026-02-01", self.repo)
        self.change_style(DATES, "- Write the dates with a zone.\n")
        self.change_style("in any language", "in all languages", "2026-03-02")
        self.sync("--update")

    def rename(self, old, new):
        os.rename(self.path(f"style.{old}"), self.path(f"style.{new}"))

    def open_findings(self):
        return sorted(name for name, rule in self.lock()["rules"].items() if rule["open"])

    def renames_rules(self, *pairs):
        path = self.source / "managed-files/portals/style.md"
        text = path.read_text()
        for old, new in pairs:
            text = re.sub(rf"block:style\.{old}(?=\s)", f"block:style.{new}", text)
        write(path, text)
        self.commit_on("2026-04-01", self.source)

    def test_a_chain_keeps_both_findings(self):
        self.finding_open_on_both()
        self.renames_rules(("names", "vars"), ("dates", "names"))
        self.rename("names", "vars")
        self.rename("dates", "names")
        self.fails("style.names: its text is now style.vars", "portals", "sync", "--update")
        self.sync("--update", "--renamed")
        self.assertEqual(self.open_findings(), ["style.names", "style.vars"])

    def test_swapped_names_are_named(self):
        self.finding_open_on_both()
        self.renames_rules(("names", "tmp"), ("dates", "names"), ("tmp", "dates"))
        said = self.run_("portals", "sync", "--update").stderr
        self.assertIn("style.dates: its text is now style.names", said)
        self.assertIn("style.names: its text is now style.dates", said)
        self.sync("--update", "--renamed")
        self.assertEqual(self.open_findings(), ["style.dates", "style.names"])

    def test_a_name_that_helen_uses_again(self):
        self.replaced()
        self.change_style(DATES, "- Write the dates with a zone.\n")
        self.sync("--update")
        self.change_style("<!-- block:style.dates -->", "<!-- block:style.days -->",
                          "2026-04-01")
        self.change_style("<!-- /block:style.dates -->",
                          "<!-- /block:style.days -->\n<!-- block:style.dates -->\n"
                          "- Something else.\n<!-- /block:style.dates -->", "2026-04-02")
        self.fails("style.dates: its text is now style.days", "portals", "sync", "--update")
        self.rename("dates", "days")
        self.sync("--update")
        self.assertEqual(self.open_findings(), ["style.days"])

    def test_a_whole_portal_with_another_name(self):
        self.local("style", "## Style\n\nMine.\n")
        self.sync()
        self.commit_on("2026-02-01", self.repo)
        self.change_style("in any language", "in all languages")
        self.sync("--update")
        path = self.source / "managed-files/portals/style.md"
        write(self.source / "managed-files/portals/prose.md",
              path.read_text().replace("block:style.", "block:prose."))
        os.remove(path)
        self.commit_on("2026-05-01", self.source)
        os.rename(self.path("style"), self.path("prose"))
        self.table('agents = ["about", "prose"]\n')
        self.sync("--update")
        self.assertEqual(self.open_findings(), ["prose"])

    def test_a_rule_that_takes_a_name_that_is_used_here(self):
        self.finding_open_on_both()
        path = self.source / "managed-files/portals/style.md"
        text = path.read_text()
        start = text.index("<!-- block:style.names -->")
        stop = text.index("<!-- /block:style.names -->\n") + len("<!-- /block:style.names -->\n")
        write(path, (text[:start] + text[stop:]).replace("block:style.dates", "block:style.names"))
        self.commit_on("2026-04-01", self.source)
        self.fails("helen renamed it to style.names", "portals", "sync", "--update")
        self.path("style.dates").unlink()
        self.fails("style.dates: its text is now style.names", "portals", "sync", "--update")
        self.sync("--update", "--renamed")
        self.assertEqual(self.open_findings(), ["style.names"])

    def test_renamed_without_the_options_of_the_refusal(self):
        self.finding_open_on_both()
        self.renames_rules(("names", "tmp"), ("dates", "names"), ("tmp", "dates"))
        self.fails("portals sync --update --renamed", "portals", "sync", "--update")
        before = self.agents()
        self.fails("Add the options", "portals", "sync", "--renamed")
        self.assertEqual(self.agents(), before)

    def test_renamed_with_nothing_left_to_confirm(self):
        self.replaced()
        self.change_style(DATES, "- Write the dates with a zone.\n")
        self.sync("--update", "--renamed")

    def test_a_similar_rule_is_not_taken_for_a_renamed_one(self):
        test = "- Use `make test` to run the tests before you commit a change.\n"
        lint = "- Use `make lint` to run the linter before you commit a change.\n"
        self.change_style("<!-- block:style.dates -->\n" + DATES,
                          "<!-- block:style.dates -->\n" + test)
        self.change_style("- Name variables for what they hold, in any language.\n", lint,
                          "2026-03-02")
        self.local("style.dates", OWN_DATES)
        self.sync("--update")
        self.commit_on("2026-03-03", self.repo)
        self.change_style(test, "- Ask first.\n", "2026-04-01")
        self.change_style("the linter", "a linter", "2026-04-02")
        self.assertIn("REVIEW  style.dates", self.sync("--update"))

    def test_code_in_a_list_is_compared_as_before(self):
        helen = load(HELEN)
        code = "1. Run the checks:\n\n       make lint\n       make test\n"
        self.assertFalse(helen.same_words(code, code.replace("lint\n       make", "lint make")))

    def test_a_default_that_helen_changes(self):
        self.change_style(DATES, "- Dates on @branch@.\n")
        self.local("style.dates", "- Dates on main, always.\n")
        self.sync("--update")
        self.commit_on("2026-03-02", self.repo)
        self.change_style('branch = "main"', 'branch = "trunk"', "2026-04-01")
        self.assertIn("changed a default", self.sync("--update"))

    def test_indented_code_that_looks_like_a_list(self):
        helen = load(HELEN)
        self.assertFalse(helen.same_words("Example:\n\n    - a:\n        b: 1\n",
                                          "Example:\n\n    - a:\n      b: 1\n"))
        self.assertTrue(helen.same_words("- One\n\n    - two\n      words\n",
                                         "- One\n\n    - two words\n"))


class RenameTest(PortalsBase):
    """helen gave a rule another name."""

    def test_the_same_text_under_another_name(self):
        self.replaced()
        self.change_style("block:style.dates -->\n" + DATES + "<!-- /block:style.dates",
                          "block:style.days -->\n" + DATES + "<!-- /block:style.days")
        self.fails("helen renamed it to style.days: rename .helen/portals/local/style.dates.md "
                   "to .helen/portals/local/style.days.md", "portals", "sync", "--update")

    def test_a_dropped_rule(self):
        self.table('agents = ["about", "style"]\n[portals.style]\ndrop = ["names"]\n')
        self.sync()
        text = (self.source / "managed-files/portals/style.md").read_text()
        write(self.source / "managed-files/portals/style.md",
              text.replace("style.names", "style.naming"))
        self.commit_on("2026-03-01", self.source)
        self.fails("helen renamed it to style.naming: write naming in place of names in "
                   "[portals.style]", "portals", "sync", "--update")

    def test_reworded_and_renamed_is_only_a_possibility(self):
        self.replaced()
        self.change_style("block:style.dates -->\n" + DATES + "<!-- /block:style.dates",
                          "block:style.days -->\n"
                          + DATES.replace("every page", "each page")
                          + "<!-- /block:style.days")
        self.fails("Its new name can be style.days", "portals", "sync", "--update")

    def test_a_new_rule_that_is_not_like_it(self):
        self.replaced()
        self.change_style("block:style.dates -->\n" + DATES + "<!-- /block:style.dates",
                          "block:style.units -->\n- Give a unit with each number.\n"
                          "<!-- /block:style.units")
        self.fails("helen has no such rule", "portals", "sync", "--update")
        said = self.run_("portals", "sync", "--update").stderr
        self.assertNotIn("renamed", said)
        self.assertNotIn("new name", said)


class BaseTest(PortalsBase):
    """helen's text as it was at the last sync, which both sides changed from."""

    def base(self):
        return (self.folder / "portals/base/style.dates.md")

    def test_a_local_copy_that_nobody_changed_takes_helens_text(self):
        self.local("style.dates", DATES)
        self.sync()
        self.assertEqual(self.base().read_text(), DATES)
        self.change_style(DATES, "- Write absolute dates, with the zone.\n")
        said = self.ok("portals", "compare", "--update")
        self.assertIn("style.dates.md would be removed", said)
        said = self.sync("--update")
        self.assertIn("removed .helen/portals/local/style.dates.md", said)
        self.assertNotIn("REVIEW", said)
        self.assertIn("with the zone", self.agents())
        self.assertFalse(self.path("style.dates").exists())
        self.assertFalse(self.base().exists())
        self.check()

    def test_the_base_of_a_finding_stays_until_the_decision(self):
        self.replaced()
        self.assertEqual(self.base().read_text(), DATES)
        self.change_style(DATES, "- Write absolute dates, with the zone.\n")
        said = self.sync("--update")
        self.assertIn("base    .helen/portals/base/style.dates.md", said)
        self.assertIn("+- Write absolute dates, with the zone.", said)
        self.change_style("with the zone", "with its zone", "2026-04-01")
        self.assertIn("REVIEW", self.sync("--update"))
        self.assertEqual(self.base().read_text(), DATES)
        self.ok("portals", "decide", "style.dates", "local")
        self.assertIn("with its zone", self.base().read_text())
        self.check()

    def test_the_base_goes_with_the_local_portal(self):
        self.replaced()
        self.path("style.dates").unlink()
        self.sync()
        self.assertFalse(self.base().exists())
        self.check()

    def test_an_edit_of_a_base_is_found(self):
        self.replaced()
        write(self.base(), "- Other.\n")
        self.fails("edited: .helen/portals/base/style.dates.md", "portals", "check")

    def test_a_lock_file_without_bases(self):
        self.replaced()
        lock = self.lock()
        del lock["files"][".helen/portals/base/style.dates.md"]
        write(self.folder / "portals-lock.json", json.dumps(lock))
        self.base().unlink()
        self.change_style(DATES, "- Write absolute dates, with the zone.\n")
        said = self.sync("--update")
        self.assertIn("REVIEW  style.dates", said)
        self.assertNotIn("base    ", said)


class CarryTest(PortalsBase):
    """A paragraph that a repository put before or after helen's text."""

    ZONE = "- Give the time zone too.\n"
    NEW = "- Write absolute dates, with the zone.\n"

    def carried(self, here, expected):
        self.local("style.dates", here)
        self.sync()
        self.change_style(DATES, self.NEW)
        self.assertIn("would get helen's new text", self.ok("portals", "compare", "--update"))
        said = self.sync("--update")
        self.assertNotIn("REVIEW", said)
        self.assertEqual(self.path("style.dates").read_text(), expected)
        self.assertEqual(self.lock()["rules"]["style.dates"]["decision"], "carried")
        self.check()
        self.assertNotIn("REVIEW", self.sync())

    def test_after_and_before(self):
        self.carried(DATES + self.ZONE, self.NEW + self.ZONE)

    def test_before(self):
        self.carried(self.ZONE + "\n" + DATES, self.ZONE + "\n" + self.NEW)

    def test_again_and_an_edit_of_the_addition(self):
        self.carried(DATES + self.ZONE, self.NEW + self.ZONE)
        self.local("style.dates", self.NEW + "- Give UTC.\n")
        self.assertNotIn("REVIEW", self.sync())
        self.change_style("with the zone", "with its zone", "2026-04-01")
        self.assertNotIn("REVIEW", self.sync("--update"))
        self.assertIn("with its zone.\n- Give UTC.", self.agents())

    def test_what_is_not_carried(self):
        for here in (DATES.replace("every page", "each page") + self.ZONE,
                     DATES + "  And the zone.\n", DATES + "  - Also the zone.\n",
                     DATES + self.NEW + self.ZONE):
            with self.subTest(here=here):
                self.local("style.dates", here)
                self.sync("--update")
                self.change_style(DATES, self.NEW)
                self.assertIn("REVIEW  style.dates", self.sync("--update"))
                self.assertEqual(self.path("style.dates").read_text(), here)
                self.change_style(self.NEW, DATES, "2026-04-01")
                self.path("style.dates").unlink()
                self.sync("--update")

    def test_helen_has_the_addition_now(self):
        self.local("style.dates", DATES + self.ZONE)
        self.sync()
        self.change_style(DATES, DATES + self.ZONE)
        said = self.sync("--update")
        self.assertNotIn("REVIEW", said)
        self.assertIn("is the same as helen's text now", said)


class ReviewTest(PortalsBase):
    """Ways in which a text of the repository could be lost, or a change not seen."""

    NEW = "- Write absolute dates, with the zone.\n"

    def copy_of_helens(self, here=DATES):
        self.local("style.dates", here)
        self.sync()

    def helen_rewords(self):
        self.change_style(DATES, self.NEW)
        return self.sync("--update")

    def test_an_edit_of_a_base_deletes_nothing(self):
        self.local("style.dates", OWN_DATES)
        self.sync()
        write(self.folder / "portals/base/style.dates.md", OWN_DATES)
        self.fails("edit .helen/portals/local/style.dates.md", "portals", "sync")
        self.sync("--force")
        self.assertEqual(self.path("style.dates").read_text(), OWN_DATES)
        self.assertEqual((self.folder / "portals/base/style.dates.md").read_text(), DATES)

    def test_only_the_lines_of_the_base_are_deleted(self):
        for here in (DATES.replace("dates in", "dates\n  in"),
                     "<!-- block:mine -->\n" + DATES + "<!-- /block:mine -->\n",
                     DATES.replace("page", "page  \n ")):
            with self.subTest(here=here):
                self.copy_of_helens(here)
                self.helen_rewords()
                self.assertEqual(self.path("style.dates").read_text(), here)
                self.path("style.dates").unlink()
                self.change_style(self.NEW, DATES, "2026-04-01")
                self.sync("--update")

    def test_an_addition_with_markers_is_not_carried(self):
        for added in ("<!-- block:mine -->\n- Mine.\n<!-- /block:mine -->\n",
                      "<!-- block:mine -->\n- Mine.\n<!-- /block:mine -->\n- More.\n"):
            with self.subTest(added=added):
                self.copy_of_helens(DATES + added)
                self.assertIn("REVIEW  style.dates", self.helen_rewords())
                self.assertEqual(self.path("style.dates").read_text(), DATES + added)
                self.path("style.dates").unlink()
                self.change_style(self.NEW, DATES, "2026-04-01")
                self.sync("--update")

    def rename(self, text=DATES):
        self.change_style("block:style.dates -->\n" + DATES + "<!-- /block:style.dates",
                          "block:style.days -->\n" + text + "<!-- /block:style.days")
        os.rename(self.path("style.dates"), self.path("style.days"))
        return self.sync("--update")

    def test_renamed_and_reworded_gives_a_finding(self):
        self.replaced()
        self.assertIn("REVIEW  style.days", self.rename(DATES.replace("every", "each")))
        self.check()

    def test_a_finding_stays_after_a_rename(self):
        self.replaced()
        self.helen_rewords()
        self.change_style("block:style.dates -->\n" + self.NEW + "<!-- /block:style.dates",
                          "block:style.days -->\n" + self.NEW + "<!-- /block:style.days",
                          "2026-04-01")
        os.rename(self.path("style.dates"), self.path("style.days"))
        said = self.sync("--update")
        self.assertIn("REVIEW  style.days", said)
        self.assertEqual((self.folder / "portals/base/style.days.md").read_text(), DATES)
        self.assertFalse((self.folder / "portals/base/style.dates.md").exists())
        self.check()

    def test_a_setting_of_this_repository_deletes_nothing(self):
        self.change_style(DATES, "- Dates on @branch@.\n")
        self.local("style.dates", "- Dates on main.\n")
        self.sync("--update")
        self.table('agents = ["about", "style"]\n[portals.style]\nbranch = "trunk"\n')
        self.sync()
        self.assertEqual(self.path("style.dates").read_text(), "- Dates on main.\n")

    def test_a_text_written_since_the_last_sync_is_not_deleted(self):
        self.replaced()
        self.local("style.dates", DATES)
        self.assertIn("REVIEW  style.dates", self.helen_rewords())
        self.assertEqual(self.path("style.dates").read_text(), DATES)

    def test_a_new_value_with_a_new_text_deletes_nothing(self):
        self.change_style(DATES, "- Dates on @branch@.\n")
        self.local("style.dates", "- Dates on main.\n")
        self.sync("--update")
        self.table('agents = ["about", "style"]\n[portals.style]\nbranch = "trunk"\n')
        self.change_style("Dates on", "Date on", "2026-04-01")
        self.assertIn("REVIEW  style.dates", self.sync("--update"))
        self.assertEqual(self.path("style.dates").read_text(), "- Dates on main.\n")

    def test_a_bad_marker_in_an_addition_is_refused_in_words(self):
        self.copy_of_helens(DATES + "- Mine.\n")
        self.local("style.dates", DATES + "<!-- block:my+rule -->\n")
        self.change_style(DATES, self.NEW)
        done = self.run_("portals", "sync", "--update")
        self.assertNotIn("Traceback", done.stderr)

    def test_an_addition_to_a_rule_with_a_hard_line_break(self):
        self.copy_of_helens(DATES + "- Mine.\n")
        self.change_style(DATES, "- Write dates.  \nWith the zone.\n")
        self.assertNotIn("REVIEW", self.sync("--update"))
        self.assertIn("dates.  \nWith the zone.\n- Mine.", self.path("style.dates").read_text())

    def two_rules_and_a_finding(self):
        """`names` takes a setting, and `dates` has an open finding."""
        self.change_style("in any language", "in @branch@")
        self.local("style.names", "- Name variables for what they hold, in main.\n")
        self.local("style.dates", OWN_DATES)
        self.sync("--update")
        self.commit_on("2026-02-01", self.repo)
        self.change_style(DATES, self.NEW)
        self.sync("--update")
        return self.folder / "portals/base/style.names.md"

    def test_a_decision_leaves_the_other_bases(self):
        base = self.two_rules_and_a_finding()
        before = base.read_text()
        self.ok("portals", "decide", "style.dates", "local")
        self.assertEqual(base.read_text(), before)
        self.assertIn("portals/base/style.names.md", " ".join(self.lock()["files"]))

    def test_a_decision_after_a_new_value_deletes_nothing_later(self):
        base = self.two_rules_and_a_finding()
        self.table('agents = ["about", "style"]\n[portals.style]\nbranch = "trunk"\n')
        self.ok("portals", "decide", "style.dates", "local")
        self.assertIn("in trunk", base.read_text())
        self.check()
        self.change_style("Name variables", "Name each variable", "2026-04-01")
        self.assertIn("REVIEW  style.names", self.sync("--update"))
        self.assertIn("in main", self.path("style.names").read_text())


class DecideTest(PortalsBase):
    def setUp(self):
        super().setUp()
        self.replaced()
        self.change_style(DATES, "- Write absolute dates, with the zone.\n")
        self.sync("--update")

    def decide(self, choice):
        return self.ok("portals", "decide", "style.dates", choice)

    def test_a_decision_settles_it_until_a_text_changes(self):
        for choice in ("local", "to-helen"):
            with self.subTest(choice=choice):
                self.decide(choice)
                self.assertNotIn("REVIEW", self.check())
                self.assertNotIn("REVIEW", self.sync("--update"))
                self.change_style("with the zone", f"with the zone, {choice}")
                self.assertIn("REVIEW", self.sync("--update"))
        self.decide("local")
        self.local("style.dates", OWN_DATES + "  More.\n")
        self.assertIn("the text here changed after the decision local", self.sync())
        self.fails("there is no open finding about style.names",
                   "portals", "decide", "style.names", "local")

    def test_take_helen(self):
        self.decide("take-helen")
        self.assertFalse(self.path("style.dates").exists())
        self.assertIn("with the zone", self.agents())
        self.assertNotIn(OWN_DATES, self.agents())
        self.assertNotIn("REVIEW", self.check())

    def test_take_helen_keeps_what_git_does_not_have(self):
        self.local("style.dates", OWN_DATES + "  More.\n")
        self.sync()
        self.fails("the last commit does not hold it", "portals", "decide", "style.dates",
                   "take-helen")
        self.assertIn("More.", self.path("style.dates").read_text())

    def test_to_helen_and_then_helen_has_it(self):
        self.assertIn("open a pull request to helen", self.decide("to-helen"))
        self.change_style("- Write absolute dates, with the zone.\n", OWN_DATES)
        said = self.sync("--update")
        self.assertNotIn("REVIEW", said)
        self.assertIn("is the same as helen's text now: delete it", said)

    def test_setting(self):
        self.fails("still differs", "portals", "decide", "style.dates", "setting")
        self.change_style("with the zone", "with the @zone@")
        text = (self.source / "managed-files/portals/style.md").read_text()
        write(self.source / "managed-files/portals/style.md", '#: zone = "UTC"\n' + text)
        self.commit_on("2026-04-01", self.source)
        self.local("style.dates", "- Write absolute dates, with the hour.\n")
        self.sync("--update")
        self.table('agents = ["about", "style"]\n[portals.style]\nzone = "hour"\n')
        self.decide("setting")
        self.assertFalse(self.path("style.dates").exists())
        self.assertIn("with the hour", self.agents())
        self.assertNotIn("REVIEW", self.check())

    def test_it_refuses_after_an_edit(self):
        write(self.repo / "AGENTS.md", self.agents() + "x\n")
        self.fails("run portals check", "portals", "decide", "style.dates", "local")


class HereTest(PortalsBase):
    """helen itself, whose shared portals are in the same repository."""

    def setUp(self):
        super().setUp()
        write(self.repo / "managed-files/portals/style.md", STYLE)
        write(self.repo / "managed-files/portals/other.md", STYLE.replace("style", "other"))
        self.table('source = "here"\nagents = ["about", "style"]\n')

    def test_portals_at_the_top(self):
        os.rename(self.repo / "managed-files/portals", self.repo / "portals")
        self.sync()
        self.assertIn('<!-- block:style source="portals/style.md" -->', self.agents())
        self.ok("portals", "check")

    def test_it_needs_no_commit_and_makes_no_copy(self):
        self.assertIn("2 portal(s) from this repository", self.sync())
        self.assertIn('<!-- block:style source="managed-files/portals/style.md" -->', self.agents())
        self.assertIn("Work lands on main.", self.agents())
        self.assertFalse((self.folder / "portals/shared").exists())
        lock = self.lock()
        self.assertNotIn("commit", lock)
        self.assertEqual(list(lock["shared"]), ["style"])
        os.rename(self.source, self.tmp / "gone")
        self.check()
        self.assertNotIn("wrote", self.sync("--update"))

    def test_sync_makes_no_copy_of_helen_in_helen(self):
        self.sync()
        self.ok("check")
        for args in ((), ("--all",), ("--update", "--force")):
            self.fails("nothing to copy. Run portals sync", "sync", *args)
        self.assertFalse((self.folder / "helen.py").exists())
        self.assertFalse((self.folder / "lock.json").exists())
        write(self.repo / "scripts/helen.py", "")
        write(self.repo / "plugins/plug/skills/one/SKILL.md", "x\n")
        self.fails("this is a checkout of helen", "add", "one")
        self.assertFalse((self.folder / "lock.json").exists())
        # sync removes what it copied before.
        write(self.folder / "lock.json", '{"files": {}}')
        self.assertIn("synced 0 skill(s)", self.ok("sync"))
        for name in ("lock.json", "helen.py"):
            (self.folder / name).unlink()
        # With files of another kind, there is something to copy.
        config = self.folder / "config.toml"
        config.write_text(config.read_text() + "[rules]\nrules = []\n")
        self.fails("no lock.json; run sync", "check")

    def test_a_shared_portal_that_changed_without_a_sync(self):
        self.sync()
        write(self.repo / "managed-files/portals/style.md", STYLE.replace("Work lands", "All work lands"))
        self.fails("changed since the last sync: portal style in managed-files/portals; run portals sync",
                   "portals", "check")
        self.sync()
        self.assertIn("All work lands", self.agents())
        self.check()
        # Nobody uses this one here.
        write(self.repo / "managed-files/portals/other.md", "x\n")
        self.check()

    def test_an_edit_names_the_file_in_portals(self):
        self.sync()
        write(self.repo / "AGENTS.md", self.agents().replace("Work lands", "It lands"))
        self.fails("edit .helen/portals/local/style.md, or managed-files/portals/style.md", "portals", "check")

    def test_a_rule_that_is_replaced_and_changes(self):
        self.local("style.dates", OWN_DATES)
        self.sync()
        write(self.repo / "managed-files/portals/style.md", STYLE.replace(DATES, "- Write dates.\n"))
        self.assertIn("REVIEW  style.dates", self.sync())
        self.assertIn(OWN_DATES, self.agents())

    def test_a_change_to_helen_as_the_source(self):
        self.sync()
        self.table('agents = ["about", "style"]\n')
        self.assertIn("from helen", self.sync())
        lock = self.lock()
        self.assertTrue(lock["commit"])
        self.assertIn("updated", lock)
        self.assertNotIn("shared", lock)
        self.check()

    def test_what_does_not_fit(self):
        self.fails("--from is for a source that is a repository", "portals", "sync", "--from",
                   str(self.source))
        self.table('source = "me/mine"\nagents = ["about", "style"]\n')
        self.fails('source is "helen" or "here"', "portals", "sync")


SKILL = """\
---
name: one
description: Does one.
---

# One

<!-- block:one.extension -->
Read `<top>/.helen/skills/extensions/one.md`.
<!-- /block:one.extension -->

Then do it.

_Version: 3_
_Last modified: 2026-01-01_
"""
EXTENSION = """\
# one in this repository

- Do it twice. See [the page](../../../docs/a.md#part) and [the site](https://example.com/x).

## A part

```sh
# no heading
```
"""


class CompiledSkillBase(PortalsBase):
    def setUp(self):
        super().setUp()
        write(self.source / "plugins/plug/skills/one/SKILL.md", SKILL)
        self.commit_on("2026-01-11", self.source)
        git(self.repo, "remote", "add", "origin", "git@example.com:me/mine.git")
        self.extension = self.folder / "skills/extensions/one.md"
        write(self.extension, EXTENSION)
        self.configure_skills('skills = ["one"]')

    def configure_skills(self, line, listed=("one", "two")):
        write(self.folder / "config.toml",
              f'skills = {json.dumps(listed)}\nsource = "{self.source}"\n[portals]\n'
              f'agents = ["about", "style"]\n{line}\n')

    def skill(self, name="one"):
        return (self.repo / f".agents/skills/{name}/SKILL.md").read_text()



class CompiledSkillTest(CompiledSkillBase):
    def test_the_extension_is_in_the_skill(self):
        self.ok("sync", "--all")
        text = self.skill()
        self.assertTrue(text.startswith("---\nname: one\ndescription: Does one.\n---\n"))
        self.assertTrue(text.endswith("_Version: 3_\n_Last modified: 2026-01-01_\n"))
        for part in ("- **It is `me/mine`:**", "## Additions of `me/mine`\n\n- Do it twice.",
                     "\n### A part\n", "\n# no heading\n", "(https://example.com/x)",
                     '<!-- block:one.here source=".helen/skills/extensions/one.md" -->',
                     "- **It is another repository:** ignore", "Then do it.",
                     "If neither exists, use the defaults in this file, and say so."):
            self.assertIn(part, text)
        for absent in ("one in this repository", "block:one.extension",
                       "Read `<top>/.helen/skills/extensions/one.md`."):
            self.assertNotIn(absent, text)
        # A link leads to the same file from the folder of the skill.
        link = re.search(r"\[the page\]\(([^)#]+)#part\)", text)[1]
        self.assertEqual(os.path.normpath(self.folder / "skills/compiled/one" / link),
                         str(self.repo / "docs/a.md"))
        self.assertTrue((self.repo / ".agents/skills/one/scripts/run.py").is_file())
        # The copies are as they are in helen, and so is a skill that is not compiled.
        self.assertEqual((self.folder / "skills/remote/one/SKILL.md").read_text(), SKILL)
        self.assertTrue((self.repo / ".agents/skills/two").resolve().is_relative_to(
            self.folder / "skills/remote"))
        self.ok("check")
        self.assertNotIn("wrote", self.ok("sync", "--all"))

    def test_what_changed_without_a_sync(self):
        self.ok("sync", "--all")
        write(self.extension, EXTENSION + "\nMore.\n")
        self.fails("changed since the last sync: skill one or its extension", "check")
        self.sync()
        self.assertIn("More.", self.skill())
        self.ok("check")
        write(self.source / "plugins/plug/skills/one/SKILL.md",
              SKILL.replace("Then do it.", "Then do it well."))
        self.commit_on("2026-02-01", self.source)
        self.ok("sync", "--update")
        self.fails("changed since the last sync: skill one", "check")
        self.sync()
        self.assertIn("do it well", self.skill())

    def test_an_edit_names_the_extension(self):
        self.ok("sync", "--all")
        write(self.folder / "skills/compiled/one/SKILL.md", self.skill() + "x\n")
        self.fails("edit .helen/skills/extensions/one.md", "check")
        self.fails("refusing to overwrite", "portals", "sync")
        self.sync("--force")
        self.ok("check")

    def test_a_skill_that_is_not_compiled_any_more(self):
        self.ok("sync", "--all")
        self.configure_skills("")
        self.assertIn("removed .helen/skills/compiled/one/SKILL.md", self.sync())
        self.assertFalse((self.folder / "skills/compiled").exists())
        self.assertEqual(self.skill(), SKILL)
        self.ok("check")

    def test_only_skills_and_an_agents_md_of_ones_own(self):
        mine = "Mine.\n<!-- block:x -->\n"
        write(self.repo / "AGENTS.md", mine)
        write(self.repo / "CLAUDE.md", "Another file.\n")
        text = (self.folder / "config.toml").read_text()
        write(self.folder / "config.toml", text.replace('agents = ["about", "style"]\n', ""))
        said = self.ok("sync", "--all")
        self.assertNotIn("AGENTS.md", said)
        self.assertEqual((self.repo / "AGENTS.md").read_text(), mine)
        self.assertIn("Do it twice.", self.skill())
        self.ok("check")

    def test_the_links_of_an_extension(self):
        lines = {'[a](../../../docs/a.md "T")': "docs/a.md", "[r]: ../../../docs/b.md": "docs/b.md",
                 "[c](c.md#x)": ".helen/skills/extensions/c.md",
                 "[a](<../../../my docs/d.md>)": "my docs/d.md"}
        same = ["[^1]: See the page.", "[Note]: See the page first.", "Run `x`: [n]: y.md",
                "- Text:\n\n    ```md\n    [a](b.md)\n    ```", "> ```md\n> [a](b.md)\n> ```",
                "```\n> ```\n[b](b.md)\n```", "[C](HTTPS://example.invalid/z)",
                "```md\n    ```\n[i](a.md)\n# h\n```",
                "> ```md\n>     ```\n> [i](a.md)\n> ```",
                "`[x](y.md)` and ``[x](`y`.md)``", "[h](#part)", "[m](mailto:x@example.invalid)"]
        write(self.extension, "\n\n".join([*lines, *same]) + "\n")
        self.ok("sync", "--all")
        text = self.skill()
        for line in same:
            self.assertIn(f"\n{line}\n", text)
        found = re.findall(r"(?:^\[r\]: |^\[[ac]\]\(<?)([^)>#\n\"]*[^)>#\n\"\s])", text,
                           re.M)
        self.assertEqual([os.path.normpath(self.folder / "skills/compiled/one" / path)
                          for path in found],
                         [str(self.repo / path) for path in lines.values()])
        self.assertIn('docs/a.md "T")', text)

    def test_only_the_title_of_an_extension_goes(self):
        write(self.extension, "# one here\n\n# Push\n\nText.\n")
        self.ok("sync", "--all")
        self.assertIn("\n## Push\n\nText.\n", self.skill())
        self.assertNotIn("one here", self.skill())

    def test_it_changes_no_link_of_another_skill(self):
        said = self.sync("--force") if (self.folder / "skills/remote/one").exists() else ""
        self.assertEqual(said, "")
        self.configure_skills("")
        self.sync()
        self.assertFalse((self.repo / ".agents/skills").exists())
        self.ok("sync")
        link = self.repo / ".agents/skills/two"
        link.unlink()
        write(link / "SKILL.md", "Mine.\n")
        self.configure_skills('skills = ["one"]')
        self.sync()
        self.assertEqual(self.skill("two"), "Mine.\n")
        self.assertIn("Do it twice.", self.skill())

    def test_a_folder_that_is_a_link(self):
        """--force does not go through it, neither to write nor to delete."""
        self.ok("sync")
        place, remote = self.folder / "skills/compiled/one", self.folder / "skills/remote/one"
        place.parent.mkdir()
        place.symlink_to("../remote/one")
        for args in ((), ("--force",)):
            self.fails("so sync does not touch it:\n  .helen/skills/compiled/one\n",
                       "portals", "sync", *args)
        place.unlink()
        self.sync()
        shutil.rmtree(place)
        place.symlink_to("../remote/one")
        self.configure_skills("")
        self.fails("so sync does not touch it", "portals", "sync", "--force")
        self.assertEqual((remote / "SKILL.md").read_text(), SKILL)
        self.assertTrue((remote / "scripts/run.py").is_file())
        place.unlink()
        self.sync("--force")
        self.ok("check")

    def test_a_folder_in_place_of_a_file(self):
        self.ok("sync")
        place = self.folder / "skills/compiled/one/SKILL.md"
        place.mkdir(parents=True)
        self.fails("so sync does not touch it", "portals", "sync", "--force")
        write(place / "mine.md", "mine\n")
        self.fails("so sync does not touch it", "portals", "sync", "--force")
        self.assertFalse((self.repo / "AGENTS.md").exists())

    def test_an_extension_that_would_take_in_the_end_of_the_skill(self):
        self.ok("sync")
        for text in ("```sh\nx\n", "- ```sh\n  x\n  ```\n",
                     "<!-- /block:one.here -->\n\n<!-- block:q -->\n"):
            with self.subTest(text=text):
                write(self.extension, text)
                self.fails(".helen/skills/extensions/one.md cannot be compiled", "portals", "sync")
                self.assertFalse((self.folder / "skills/compiled").exists())

    def test_a_portal_with_the_name_skills(self):
        """Its table of settings is not the list of the skills to compile."""
        write(self.source / "managed-files/portals/skills.md", '#: tool = "x"\nUse @tool@.\n')
        self.commit_on("2026-01-12", self.source)
        self.table('agents = ["about", "skills"]\n[portals.skills]\ntool = "make"\n')
        self.sync()
        self.assertIn("Use make.", self.agents())
        self.assertFalse((self.folder / "skills/compiled").exists())

    def test_the_spaces_of_a_link(self):
        write(self.extension, "[b]:c.md\n\nSee [a]( b.md ) and [d]( <e f.md> ).\n")
        self.ok("sync", "--all")
        for part in ("[b]:../../extensions/c.md\n", "[a]( ../../extensions/b.md )",
                     "[d]( <../../extensions/e f.md> )"):
            self.assertIn(part, self.skill())

    def test_a_quote_ends_its_block_of_code(self):
        write(self.extension, "> ```\n> x\n\n# After [k](k.md)\n")
        self.ok("sync", "--all")
        self.assertIn("\n## After [k](../../extensions/k.md)\n", self.skill())

    def test_a_script_keeps_its_right_to_run(self):
        """git and `sync` keep it too, also for a file without `#!`."""
        self.ok("sync", "--all")
        remote = self.folder / "skills/remote/one/scripts/run.py"
        script = self.folder / "skills/compiled/one/scripts/run.py"
        for mode in (0o755, 0o644):
            remote.chmod(mode)
            self.fails("changed since the last sync: skill one", "check")
            self.assertIn("wrote .helen/skills/compiled/one/scripts/run.py", self.sync())
            self.assertEqual(script.stat().st_mode & 0o111, mode & 0o111)
            self.assertNotIn("wrote", self.sync())

    def test_shared_portals_behind_a_link(self):
        self.ok("sync", "--all")
        shared = self.folder / "portals/shared"
        shared.rename(self.repo / "elsewhere")
        shared.symlink_to("../../elsewhere")
        config = self.folder / "config.toml"
        config.write_text(config.read_text().split("[portals]")[0] + "[portals]\nagents = []\n")
        self.sync("--force")
        self.assertTrue(shared.is_symlink())
        self.assertEqual(list((self.repo / "elsewhere").iterdir()), [])

    def test_a_file_of_a_skill_that_becomes_a_folder(self):
        """sync wrote the old one, so it can replace it, in both directions."""
        self.ok("sync", "--all")
        remote = self.folder / "skills/remote/one/scripts/run.py"
        compiled = self.folder / "skills/compiled/one/scripts/run.py"
        text = remote.read_text()
        remote.unlink()
        write(remote / "part.py", text)
        self.sync()
        self.assertEqual((compiled / "part.py").read_text(), text)
        shutil.rmtree(remote)
        write(remote, text)
        self.sync()
        self.assertEqual(compiled.read_text(), text)

    def test_a_file_that_the_skill_does_not_have_any_more(self):
        self.ok("sync", "--all")
        (self.folder / "skills/remote/one/scripts/run.py").unlink()
        self.fails("changed since the last sync: skill one", "portals", "check")
        self.sync()
        self.assertFalse((self.folder / "skills/compiled/one/scripts").exists())
        self.ok("portals", "check")

    def test_an_empty_folder_in_place_of_a_file_to_remove(self):
        self.ok("sync", "--all")
        place = self.folder / "skills/compiled/one/SKILL.md"
        place.unlink()
        place.mkdir()
        self.configure_skills("")
        self.fails("so sync does not touch it", "portals", "sync", "--force")
        self.assertTrue((self.folder / "skills/compiled/one/scripts/run.py").is_file())
        place.rmdir()
        self.sync("--force")
        self.assertFalse((self.folder / "skills/compiled/one").exists())

    def test_a_file_in_place_of_a_folder(self):
        self.ok("sync")
        write(self.folder / "skills/compiled/one", "mine\n")
        self.fails("so sync does not touch it", "portals", "sync", "--force")
        self.assertEqual((self.folder / "skills/compiled/one").read_text(), "mine\n")

    def test_a_folder_of_skills_that_is_a_link(self):
        """The user made that link, and the copies are behind it."""
        self.ok("sync")
        (self.folder / "skills").rename(self.repo / "shared-skills")
        (self.folder / "skills").symlink_to("../shared-skills")
        self.sync()
        self.assertTrue((self.folder / "skills").is_symlink())
        self.assertEqual((self.folder / "skills/remote/one/SKILL.md").read_text(), SKILL)
        self.assertIn("Do it twice.", self.skill())

    def test_a_file_that_sync_did_not_write(self):
        self.ok("sync", "--all")
        write(self.folder / "skills/compiled/one/__pycache__/x.pyc", "x")
        self.ok("check")
        write(self.folder / "skills/compiled/one/extra.md", "x\n")
        self.fails("not from helen: .helen/skills/compiled/one/extra.md", "check")

    def test_the_name_of_a_repository_without_a_remote(self):
        git(self.repo, "remote", "remove", "origin")
        self.commit_on("2026-01-12", self.repo)
        tree = self.tmp / "wt-fix"
        git(self.repo, "worktree", "add", "-q", str(tree))
        done = subprocess.run(["python3", str(HELEN), "sync", "--all"], cwd=tree, env=ENV,
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("It is `repo`", (tree / ".agents/skills/one/SKILL.md").read_text())

    def test_what_is_in_the_way(self):
        self.ok("sync")
        place = self.folder / "skills/compiled/one/SKILL.md"
        write(place, "Mine.\n")
        self.fails("already there and not made by sync", "portals", "sync")
        self.assertEqual(place.read_text(), "Mine.\n")
        place.unlink()
        write(self.tmp / "outside.md", "Outside.\n")
        place.symlink_to(self.tmp / "outside.md")
        self.fails("already there and not made by sync", "portals", "sync")
        self.sync("--force")
        self.assertEqual((self.tmp / "outside.md").read_text(), "Outside.\n")
        self.assertFalse(place.is_symlink())
        self.ok("check")
        # A folder where the link of a compiled skill has to be.
        link = self.repo / ".agents/skills/one"
        link.unlink()
        write(link / "SKILL.md", "x\n")
        write(self.extension, EXTENSION + "More.\n")
        self.fails("already there and not made by sync", "portals", "sync")
        self.assertNotIn("More.", place.read_text())

    def test_folders_that_are_gone_or_have_only_a_cache(self):
        self.ok("sync", "--all")
        shutil.rmtree(self.folder / "skills/compiled")
        self.configure_skills("")
        self.sync("--force")
        self.assertEqual(self.skill(), SKILL)
        self.configure_skills('skills = ["one"]')
        self.sync()
        write(self.folder / "skills/compiled/one/scripts/__pycache__/run.pyc", "x")
        self.configure_skills("")
        self.sync()
        self.assertFalse((self.folder / "skills/compiled").exists())
        # A folder without the skill in it is no place for the link.
        write(self.folder / "skills/compiled/one/scripts/__pycache__/run.pyc", "x")
        self.configure_skills('skills = ["one"]')
        self.ok("sync")
        self.assertEqual(self.skill(), SKILL)

    def test_the_name_stays_in_a_fork(self):
        self.ok("sync", "--all")
        git(self.repo, "remote", "set-url", "origin", "https://example.com/you/fork")
        self.ok("check")
        self.assertNotIn("wrote", self.sync())
        self.sync("--force")
        self.assertIn("It is `you/fork`", self.skill())
        # Also when --force replaces an edit.
        git(self.repo, "remote", "set-url", "origin", "https://example.com/they/fork")
        write(self.repo / "AGENTS.md", self.agents().replace("make test", "make check"))
        self.sync("--force")
        self.assertIn("It is `they/fork`", self.skill())

    def test_what_cannot_be_compiled(self):
        self.ok("sync")
        for line, listed, message in (
                ('skills = ["gone"]', ("one",), "gone is not in `skills` at the top"),
                ('skills = "one"', ("one",), "wrong type")):
            with self.subTest(message=message):
                self.configure_skills(line, listed)
                self.fails(message, "portals", "sync")
        write(self.folder / "skills/extensions/two.md", "x\n")
        self.configure_skills('skills = ["two"]')
        self.fails("does not mark the step that reads the extension", "portals", "sync")


class LayeredExtensionTest(CompiledSkillBase):
    """Several files of skills/extensions/ in one compiled skill."""

    LAYERS = 'skills = ["one"]\nextensions = { one = ["org.md", "one.md"] }'

    def test_two_layers_in_order(self):
        write(self.folder / "skills/extensions/org.md",
              "# The organization\n\n- Ask first. See [the rules](../../../docs/org.md).\n")
        self.configure_skills(self.LAYERS)
        self.ok("sync", "--all")
        text = self.skill()
        self.assertLess(text.index("- Ask first."), text.index("- Do it twice."))
        self.assertEqual(text.count("## Additions of `me/mine`"), 1)
        self.assertIn("[the rules](../../../../docs/org.md)", text)
        self.assertIn('<!-- block:one.here-2 source=".helen/skills/extensions/one.md" -->', text)
        self.ok("check")
        write(self.folder / "skills/extensions/org.md", "- Ask twice.\n")
        self.fails("skill one or its extension", "check")

    def test_a_layer_that_is_missing(self):
        self.configure_skills(self.LAYERS)
        self.ok("sync", "--all")
        self.assertIn("- Do it twice.", self.skill())
        self.extension.unlink()
        self.ok("sync", "--all")
        self.assertNotIn("Additions of", self.skill())
        self.assertIn("take it out of `skills`", self.sync())
        self.ok("check")

    def test_what_extensions_takes(self):
        for line, message in (
                ('extensions = { two = ["a.md"] }', "two is not in `skills` of [portals]"),
                ('skills = ["one"]\nextensions = { one = ["../a.md"] }', "takes a list of names"),
                ('skills = ["one"]\nextensions = { one = [] }', "takes a list of names"),
                ('skills = ["one"]\nextensions = { one = ["a.md", "a.md"] }', "each once")):
            with self.subTest(line=line):
                self.configure_skills(line)
                self.fails(message, "portals", "sync")


UNITS = """\
<!-- block:units.metric -->
- Give each number its unit.
<!-- /block:units.metric -->
"""


class OtherSourceTest(PortalsBase):
    """A portal that comes from a repository that is not helen."""

    TABLE = ('agents = ["about", "style", "units"]\ntrusted = ["them/theirs"]\n'
             '[portals.units]\nsource = "them/theirs"\n')

    def setUp(self):
        super().setUp()
        self.theirs = self.tmp / "theirs"
        self.theirs.mkdir()
        git(self.theirs, "init", "-q", "-b", "main")
        write(self.theirs / "portals/units.md", UNITS)
        self.commit_on("2026-01-05", self.theirs)
        self.table(self.TABLE)

    def run_(self, *args, **kwargs):
        with mock.patch.dict(ENV, GIT_CONFIG_COUNT="1",
                             GIT_CONFIG_KEY_0=f"url.{self.theirs}.insteadOf",
                             GIT_CONFIG_VALUE_0="https://github.com/them/theirs"):
            return super().run_(*args, **kwargs)

    def change_units(self):
        write(self.theirs / "portals/units.md", UNITS.replace("its unit", "a unit"))
        self.commit_on("2026-03-01", self.theirs)

    def test_two_sources(self):
        self.sync()
        self.assertIn("Give each number its unit.", self.agents())
        self.assertIn("Work lands on main.", self.agents())
        self.assertEqual((self.folder / "portals/shared/units.md").read_text(), UNITS)
        self.assertEqual(self.lock()["sources"]["units"]["source"], "them/theirs")
        self.check()
        # At the commit of the lock file until --update.
        self.change_units()
        self.sync()
        self.assertIn("its unit", self.agents())
        self.sync("--update")
        self.assertIn("a unit", self.agents())

    def test_a_finding_for_each_and_decide_offline(self):
        self.local("style.dates", OWN_DATES)
        self.local("units.metric", "- Give units.\n")
        self.sync()
        self.commit_on("2026-02-01", self.repo)
        self.change_units()
        self.change_style(DATES, "- Write absolute dates, with the zone.\n")
        said = self.sync("--update")
        self.assertIn("them/theirs changed the text", said)
        self.assertIn("theirs  them/theirs: portals/units.md, rule metric", said)
        self.assertIn("helen changed the text", said)
        os.rename(self.theirs, self.tmp / "away")
        self.ok("portals", "decide", "units.metric", "take-helen")
        self.ok("portals", "decide", "style.dates", "local")
        self.assertIn("a unit", self.agents())
        self.assertIn("sources", self.lock())
        self.check()

    def test_with_source_here(self):
        write(self.repo / "portals/style.md", STYLE)
        self.table('source = "here"\n' + self.TABLE)
        self.sync()
        self.assertIn('source=".helen/portals/shared/units.md"', self.agents())
        self.assertIn('source="portals/style.md"', self.agents())
        self.assertFalse((self.folder / "portals/shared/style.md").exists())
        self.check()

    def test_a_source_that_sync_has_not_read(self):
        self.local("style.dates", OWN_DATES)
        self.sync()
        self.commit_on("2026-02-01", self.repo)
        self.change_style(DATES, "- Write dates.\n")
        self.sync("--update")
        self.table(self.TABLE + 'ref = "v2"\n')
        self.fails("the source of portal units", "portals", "check")
        self.fails("run portals check", "portals", "decide", "style.dates", "local")

    def test_a_marker_with_another_name(self):
        write(self.theirs / "portals/units.md", UNITS.replace("units.metric", "style.names"))
        self.commit_on("2026-03-01", self.theirs)
        self.fails("them/theirs's portal units has a marker named style.names",
                   "portals", "sync")

    def test_what_is_refused(self):
        for table, message in (
                (self.TABLE.replace('trusted = ["them/theirs"]\n', ""), "another owner"),
                (self.TABLE.replace('source = "them/theirs"\n', 'ref = "x"\n'),
                 "without a `source`"),
                (self.TABLE.replace('source = "them/theirs"', 'source = "nope"'),
                 'takes source = "owner/name"'),
                (self.TABLE.replace('"units"]', '"units", "gone"]')
                 + '[portals.gone]\nsource = "them/theirs"\n', "them/theirs has no portal gone")):
            with self.subTest(message=message):
                self.table(table)
                self.fails(message, "portals", "sync")


STEPS_SKILL = """\
---
name: one
description: Does one.
---

# One

## Steps

1. **Fetch first.** Run it,
   and read it:

   ```sh
   2. not a step
   ```

2. **Test it.** Run the tests.

3. **Push it.** See [the page](../../../docs/a.md).

Then stop.

_Version: 3_
_Last modified: 2026-01-01_
"""


class SkillStepsTest(CompiledSkillBase):
    """Steps of a compiled skill that a repository replaces, drops or adds to."""

    def setUp(self):
        super().setUp()
        write(self.source / "plugins/plug/skills/one/SKILL.md", STEPS_SKILL)
        self.commit_on("2026-01-12", self.source)
        self.extension.unlink()
        self.folder_of_steps = self.folder / "portals/skill-steps/one"

    def steps(self, table="", **files):
        self.configure_skills('skills = ["one"]' + table)
        for name, text in files.items():
            write(self.folder_of_steps / f"{name.removeprefix('step_')}.md", text)

    def helen_changes(self, old, new, day="2026-03-01"):
        path = self.source / "plugins/plug/skills/one/SKILL.md"
        text = path.read_text()
        self.assertIn(old, text)
        write(path, text.replace(old, new))
        self.commit_on(day, self.source)

    def update(self):
        self.ok("sync", "--update")
        return self.sync("--update")

    def test_replace_drop_and_add(self):
        self.steps('\n[portals.skill-steps.one]\ndrop = [3]\nafter = { 1 = ["more"] }',
                   step_2="**Test here.** Run `make`.\nThen [read](../../../../docs/b.md).\n",
                   more="- And this.\n")
        self.ok("sync", "--all")
        text = self.skill()
        self.assertIn('<!-- block:one.step-2 source=".helen/portals/skill-steps/one/2.md" -->\n'
                      "2. **Test here.** Run `make`.\n   Then [read](", text)
        self.assertNotIn("Run the tests", text)
        self.assertNotIn("Push it", text)
        self.assertIn("   2. not a step", text)
        self.assertLess(text.index("   - And this."), text.index("2. **Test here.**"))
        self.assertIn("read `.helen/skills/remote/one/SKILL.md` of `me/mine`", text)
        self.assertIn("Then stop.", text)
        self.ok("check")
        self.steps('\n[portals.skill-steps.one]\ndrop = [3]\nafter = { 1 = ["more"] }',
                   more="- And that.\n")
        self.fails("skill one or its extension", "check")

    def test_with_the_extension(self):
        write(self.source / "plugins/plug/skills/one/SKILL.md",
              STEPS_SKILL.replace("## Steps", "<!-- block:one.extension -->\nRead it.\n"
                                  "<!-- /block:one.extension -->\n\n## Steps"))
        self.commit_on("2026-01-13", self.source)
        write(self.extension, EXTENSION)
        self.steps(step_2="**Test here.**\n")
        self.ok("sync", "--all")
        self.assertIn("2. **Test here.**", self.skill())
        self.assertIn("## Additions of `me/mine`", self.skill())
        self.ok("check")

    def test_helen_changes_a_replaced_step(self):
        self.steps(step_2="**Test here.**\n")
        self.ok("sync", "--all")
        self.commit_on("2026-02-01", self.repo)
        self.helen_changes("Run the tests.", "Run all the tests.")
        said = self.update()
        self.assertIn("REVIEW  one.step-2: helen changed the text", said)
        self.assertIn("helen   skill one, step 2", said)
        self.assertIn("+**Test it.** Run all the tests.", said)
        self.assertIn("2. **Test here.**", self.skill())
        self.ok("portals", "decide", "one.step-2", "take-helen")
        self.assertIn("Run all the tests.", self.skill())
        self.assertFalse((self.folder_of_steps / "2.md").exists())
        self.assertNotIn("REVIEW", self.ok("check"))

    def test_helen_gives_a_step_another_number(self):
        self.steps(step_2="**Test here.**\n")
        self.ok("sync", "--all")
        self.helen_changes("2. **Test it.**", "2. **Look.** At it.\n\n3. **Test it.**")
        self.helen_changes("3. **Push it.**", "4. **Push it.**")
        self.ok("sync", "--update")
        self.fails("2.md: at the last sync step 2 was `**Test it.**`, which is now step 3",
                   "portals", "sync")
        os.rename(self.folder_of_steps / "2.md", self.folder_of_steps / "3.md")
        self.assertNotIn("REVIEW", self.sync("--renamed"))
        self.assertIn("3. **Test here.**", self.skill())
        self.assertIn("2. **Look.** At it.", self.skill())
        self.ok("check")

    def insert_a_step(self):
        self.helen_changes("1. **Fetch first.**", "1. **Look.** At it.\n\n2. **Fetch first.**")
        self.helen_changes("2. **Test it.**", "3. **Test it.**")
        self.helen_changes("3. **Push it.**", "4. **Push it.**")
        self.ok("sync", "--update")

    def rename(self, old, new):
        os.rename(self.folder_of_steps / f"{old}.md", self.folder_of_steps / f"{new}.md")

    def test_two_steps_next_to_each_other_move(self):
        self.steps(step_2="**Test here.**\n", step_3="**Push here.**\n")
        self.ok("sync", "--all")
        self.insert_a_step()
        said = self.run_("portals", "sync").stderr
        self.assertIn("which is now step 3", said)
        self.assertIn("which is now step 4", said)
        self.rename(3, 4)
        self.rename(2, 3)
        self.fails("sync --renamed", "portals", "sync")
        self.assertNotIn("REVIEW", self.sync("--renamed"))
        self.assertIn("3. **Test here.**", self.skill())
        self.assertIn("4. **Push here.**", self.skill())
        self.ok("check")

    def test_two_steps_that_helen_swaps(self):
        self.steps(step_2="**Test here.**\n", step_3="**Push here.**\n")
        self.ok("sync", "--all")
        self.helen_changes("2. **Test it.** Run the tests.", "2. **Swap.**")
        self.helen_changes("3. **Push it.** See [the page](../../../docs/a.md).",
                           "3. **Test it.** Run the tests.")
        self.helen_changes("2. **Swap.**", "2. **Push it.** See [the page](../../../docs/a.md).")
        self.ok("sync", "--update")
        self.fails("is now step 3", "portals", "sync")
        self.rename(2, "x")
        self.rename(3, 2)
        self.rename("x", 3)
        self.assertNotIn("REVIEW", self.sync("--renamed"))
        self.ok("check")

    def test_a_step_that_helen_removes(self):
        here = "**Test it.** Run the tests.\n\n- Also run e2e.\n"
        self.steps(step_2=here)
        self.ok("sync", "--all")
        self.helen_changes("2. **Test it.** Run the tests.\n\n", "")
        self.helen_changes("3. **Push it.**", "2. **Push it.**")
        self.ok("sync", "--update")
        self.fails("gone, or has another title", "portals", "sync")
        self.fails("gone, or has another title", "portals", "sync", "--force")
        self.assertIn("REVIEW  one.step-2", self.sync("--renamed"))
        self.assertEqual((self.folder_of_steps / "2.md").read_text(), here)

    def test_an_added_text_does_not_move_by_itself(self):
        self.steps('\n[portals.skill-steps.one]\nafter = { 2 = ["more"] }', more="- And.\n")
        self.ok("sync", "--all")
        self.helen_changes("2. **Test it.** Run the tests.\n\n", "")
        self.helen_changes("3. **Push it.**", "2. **Push it.**")
        self.ok("sync", "--update")
        self.fails("more.md after 2", "portals", "sync")

    def test_every_skill_with_moved_numbers_is_named(self):
        skills = {name: self.source / f"plugins/plug/skills/{name}/SKILL.md"
                  for name in ("one", "two")}
        write(skills["two"], STEPS_SKILL.replace("name: one", "name: two")
              .replace("# one", "# two"))
        self.commit_on("2026-02-01", self.source)
        self.steps(step_2="**Test one.**\n")
        write(self.folder_of_steps.parent / "two/2.md", "**Test two.**\n")
        self.configure_skills('skills = ["one", "two"]')
        self.ok("sync", "--all", "--update")
        for path in skills.values():
            write(path, path.read_text()
                  .replace("1. **Fetch first.**", "1. **Look.**\n\n2. **Fetch first.**")
                  .replace("2. **Test it.**", "3. **Test it.**")
                  .replace("3. **Push it.**", "4. **Push it.**"))
        self.commit_on("2026-03-01", self.source)
        self.ok("sync", "--update")
        said = self.run_("portals", "sync").stderr
        self.assertIn("the steps of one changed", said)
        self.assertIn("the steps of two changed", said)

    def test_a_replacement_that_is_a_list_keeps_its_numbers(self):
        self.steps(step_2="1. First.\n2. Second.\n")
        self.ok("sync", "--all")
        self.assertIn("2. 1. First.\n   2. Second.\n", self.skill())

    def test_steps_with_the_same_text_are_not_told_apart(self):
        twice = "2. **Again.** Same.\n\n3. **Push it.**"
        self.helen_changes("3. **Push it.**", twice.replace("3. **Push", "4. **Push"), "2026-02-01")
        self.helen_changes("2. **Test it.** Run the tests.", "2. **Again.** Same.", "2026-02-02")
        self.helen_changes("2. **Again.** Same.\n\n4.", "3. **Again.** Same.\n\n4.",
                           "2026-02-03")
        self.steps(step_3="**Mine.**\n")
        self.ok("sync", "--all")
        self.helen_changes("1. **Fetch first.**", "1. **Look.**\n\n2. **Fetch first.**")
        self.helen_changes("3. **Again.**", "4. **Again.**")
        self.helen_changes("2. **Again.**", "3. **Again.**")
        self.helen_changes("4. **Push it.**", "5. **Push it.**")
        self.ok("sync", "--update")
        self.fails("3.md: at the last sync step 3", "portals", "sync")

    def test_steps_with_the_same_text_that_stay(self):
        self.helen_changes("3. **Push it.**", "3. **Test it.** Run the tests.\n\n4. **Push it.**",
                           "2026-02-01")
        self.steps(step_2="**Mine.**\n")
        self.ok("sync", "--all")
        self.helen_changes("4. **Push it.**", "4. **Push it all.**")
        self.ok("sync", "--update")
        self.sync()

    def two_lists(self):
        self.helen_changes("3. **Push it.**", "3. **Push it.**\n\nThen:\n\n1. **Tag.** Tag it.\n"
                           "2. **Tell.** Say so.\n\nAlso:\n\n", "2026-02-01")

    def test_a_number_that_two_lists_have(self):
        self.two_lists()
        self.steps('\n[portals.skill-steps.one]\ndrop = ["1-1"]\nafter = { 2-2 = ["more"] }',
                   more="- And.\n", **{"step_1-2": "**Test here.**\n"})
        self.ok("sync", "--all")
        text = self.skill()
        self.assertIn("2. **Test here.**", text)
        self.assertIn("1. **Tag.**", text)
        self.assertNotIn("**Fetch first.**", text)
        self.assertIn("Left out here: step 1 of list 1.", text)
        self.ok("check")

    def test_a_bare_number_that_two_lists_have(self):
        self.two_lists()
        self.steps(step_1="**Mine.**\n")
        self.fails("has no step 1, so it cannot be changed. Name it 1-1 or 2-1", "sync", "--all")

    def test_helen_adds_a_list_with_a_number_that_is_used(self):
        self.steps(step_2="**Test here.**\n")
        self.ok("sync", "--all")
        self.two_lists()
        self.ok("sync", "--update")
        self.fails("which is now step 1-2", "portals", "sync")
        os.rename(self.folder_of_steps / "2.md", self.folder_of_steps / "1-2.md")
        self.assertNotIn("REVIEW", self.sync("--renamed", "--update"))
        self.ok("check")

    def two_titles_alike(self):
        """Step 3, which one list has, has the title of a step in a second list."""
        self.helen_changes("3. **Push it.**", "3. **Push it.**\n\nThen:\n\n"
                           "1. **Tag.** Tag it.\n2. **Push it.** Push the tag.\n\nAlso:\n\n",
                           "2026-02-01")
        self.steps(step_3="**Push here.**\n")

    def reword_and_move(self):
        self.helen_changes("1. **Fetch first.**", "1. **Look.**\n\n2. **Fetch first.**")
        self.helen_changes("2. **Test it.**", "3. **Test it.**")
        self.helen_changes("3. **Push it.**\n\nThen:", "4. **Push it.** Now.\n\nThen:")
        self.ok("sync", "--update")

    def test_a_title_that_another_list_has(self):
        self.two_titles_alike()
        self.ok("sync", "--all")
        self.commit_on("2026-02-02", self.repo)
        self.reword_and_move()
        self.fails("which is now step 4", "portals", "sync")
        os.rename(self.folder_of_steps / "3.md", self.folder_of_steps / "4.md")
        self.assertIn("REVIEW  one.step-4", self.sync("--renamed", "--update"))

    def test_a_lock_file_without_the_steps_of_lists(self):
        self.two_titles_alike()
        self.ok("sync", "--all")
        self.commit_on("2026-02-02", self.repo)
        lock = self.lock()
        lock["skill-steps"]["one"] = {"3": lock["skill-steps"]["one"]["3"]}
        write(self.folder / "portals-lock.json", json.dumps(lock))
        self.reword_and_move()
        self.fails("which is now step 4", "portals", "sync")

    def test_a_rule_after_a_step_ends_it(self):
        helen = load(HELEN)
        self.assertEqual(helen.numbered_steps("1. One.\n---\n\nText.\n")[1][0][1], 0)

    def test_a_dropped_step_is_named(self):
        self.steps("\n[portals.skill-steps.one]\ndrop = [2]")
        self.ok("sync", "--all")
        self.assertIn("Left out here: step 2.", self.skill())
        self.commit_on("2026-02-01", self.repo)
        self.helen_changes("Run the tests.", "Run them all.")
        self.ok("sync", "--update")
        said = self.sync()
        self.assertIn("take it out of `drop`", said)
        self.assertNotIn("take-helen", said)

    def test_one_of_two_drops_renumbered(self):
        self.steps("\n[portals.skill-steps.one]\ndrop = [2, 3]")
        self.ok("sync", "--all")
        self.insert_a_step()
        said = self.run_("portals", "sync").stderr
        self.assertIn("drop of 2", said)
        self.assertIn("drop of 3", said)
        self.steps("\n[portals.skill-steps.one]\ndrop = [3]")
        self.fails("drop of 3", "portals", "sync")

    def test_edited_files_of_steps_that_helen_swaps(self):
        self.steps(step_2="**Test here.**\n", step_3="**Push here.**\n")
        self.ok("sync", "--all")
        (self.folder_of_steps / "2.md").write_text("**Test there.**\n")
        (self.folder_of_steps / "3.md").write_text("**Push there.**\n")
        self.helen_changes("2. **Test it.** Run the tests.", "2. **Swap.**")
        self.helen_changes("3. **Push it.** See [the page](../../../docs/a.md).",
                           "3. **Test it.** Run the tests.")
        self.helen_changes("2. **Swap.**",
                           "2. **Push it.** See [the page](../../../docs/a.md).")
        self.ok("sync", "--update")
        self.fails("which is now step 3", "portals", "sync")

    def test_the_same_text_in_two_files(self):
        self.steps(step_2="Not used here.\n", step_3="Not used here.\n")
        self.ok("sync", "--all")
        self.sync()
        self.ok("check")

    def test_a_number_that_this_repository_changes(self):
        self.steps('\n[portals.skill-steps.one]\nafter = { 2 = ["more"] }', more="- And.\n")
        self.ok("sync", "--all")
        self.steps('\n[portals.skill-steps.one]\nafter = { 1 = ["more"] }', more="- And.\n")
        self.sync()

    def test_a_step_that_moves_and_changes_gives_a_finding(self):
        self.steps(step_2="**Test here.**\n")
        self.ok("sync", "--all")
        self.commit_on("2026-02-01", self.repo)
        self.helen_changes("Run the tests.", "Run all the tests twice.")
        self.insert_a_step()
        self.fails("is now step 3", "portals", "sync")
        self.rename(2, 3)
        self.assertIn("REVIEW  one.step-3", self.sync("--renamed"))

    def test_decide_refuses_before_it_deletes(self):
        self.local("style.dates", OWN_DATES)
        self.steps(step_2="**Test here.**\n")
        self.ok("sync", "--all")
        self.commit_on("2026-02-01", self.repo)
        self.change_style(DATES, "- Write dates.\n")
        self.insert_a_step()
        # A sync that stops at the steps leaves the rule without a finding.
        self.fails("is now step 3", "portals", "sync", "--update")
        self.sync("--update", "--renamed")
        self.helen_changes("**Look.** At it.\n\n2.", "**Look.** At it.\n\n2. **New.**\n\n3.",
                           "2026-04-01")
        self.helen_changes("3. **Test it.**", "4. **Test it.**", "2026-04-02")
        self.helen_changes("4. **Push it.**", "5. **Push it.**", "2026-04-03")
        self.ok("sync", "--update")
        self.fails("the steps of one changed", "portals", "decide", "style.dates", "take-helen")
        self.assertTrue(self.path("style.dates").exists())

    def test_a_block_of_code_behind_a_list_marker(self):
        helen = load(HELEN)
        for first in ("1. ```sh\n   x\n   ```\n", "1. Run:\n   - ```sh\n     x\n     ```\n"):
            with self.subTest(first=first):
                text = first + "2. Two.\n3. Three.\n\nThen stop.\n"
                self.assertEqual(sorted(helen.numbered_steps(text)), [1, 2, 3])
                self.assertLess(helen.numbered_steps(text)[1][0][1],
                                helen.numbered_steps(text)[2][0][0])

    def test_a_file_that_starts_with_its_number(self):
        self.steps(step_2="2. **Test here.**\n   And more.\n")
        self.ok("sync", "--all")
        self.assertIn("2. **Test here.**\n   And more.\n", self.skill())

    def test_what_is_refused(self):
        self.ok("sync")
        for table, files, message in (
                ("", {"step_9": "x\n"}, "has no step 9"),
                ("", {"notes": "x\n"}, "notes.md is not used"),
                ("\n[portals.skill-steps.one]\ndrop = [2]", {"step_2": "x\n"}, "drops 2, and"),
                ('\n[portals.skill-steps.one]\nafter = { 2 = ["gone"] }', {}, "there is no"),
                ('\n[portals.skill-steps.one]\ndrop = ["two"]', {}, "takes drop"),
                ("\n[portals.skill-steps.two]\ndrop = [1]", {}, "two is not in `skills`"),
                ("\n[portals.skill-steps]\none = [2]", {}, "takes drop"),
                ('\n[portals.skill-steps.one]\nafter = { 1 = ["5"] }', {}, "takes drop"),
                ('\n[portals.skill-steps.one]\ndrop = [2]\nafter = { 2 = ["x"] }', {},
                 "drops 2 and adds to it")):
            with self.subTest(message=message):
                self.steps(table, **files)
                self.fails(message, "portals", "sync")
                shutil.rmtree(self.folder_of_steps, ignore_errors=True)


class SharedPortalsTest(unittest.TestCase):
    """The files in managed-files/portals/."""

    def test_each_portal_is_whole(self):
        helen = load(HELEN)
        setup = helen.helen_setup(helen.KINDS["portals"], ROOT)
        self.assertTrue(setup.texts)
        for name, text in setup.texts.items():
            with self.subTest(portal=name):
                self.assertTrue(helen.split_template(text)[1], "no #: about: line")
                for portal in helen.portals_in(text).values():
                    self.assertRegex(portal.name, rf"^{name}\.[a-z0-9-]+$")
                    self.assertIsNone(portal.parent)
                    self.assertIsNone(portal.source)
                # A repository can replace or drop a rule, and nothing else. Its AGENTS.md
                # can have the section under another heading.
                rules = helen.portals_in(text).values()
                outside = [line for number, line in enumerate(helen.lines_of(text), 1)
                           if line.strip() and not line.startswith("#: ")
                           and not any(rule.first - 1 <= number <= rule.last + 1
                                       for rule in rules)]
                self.assertEqual(outside, [])

    def test_each_marked_step_of_a_skill_can_be_compiled(self):
        helen, marked = load(HELEN), []
        for path in sorted(ROOT.glob(".agents/skills/*/SKILL.md")):
            text, name = path.read_text(), path.parent.name
            found = helen.portals_in(text)
            # A skill can show markers in a block of code, and has only this one.
            self.assertLessEqual(set(found), {f"{name}.extension"}, name)
            if found:
                marked.append(name)
                step = helen.text_in(text, found[f"{name}.extension"])
                self.assertIn(f".helen/skills/extensions/{name}.md", step)
        self.assertTrue(marked)

    def test_what_helen_installs_for_itself_is_up_to_date(self):
        """After a change to a portal, a hook or a rule, run `helen.py portals sync`, `hooks sync`
        or `rules sync`."""
        done = subprocess.run(["python3", str(HELEN), "check", "--repo", str(ROOT)],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
