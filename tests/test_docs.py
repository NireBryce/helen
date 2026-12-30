"""Checks that the book lists every skill, setting, command and option, that the messages
it quotes are in helen.py, that every page is in an index, and that every section begins
with a sentence.

It compares names, defaults and messages, and cannot tell whether a sentence is true.
factcheck checks links, headings and dates (`.agents/factcheck`), and tests/test_book.py
checks the output of commands.
"""
import ast
import datetime
import importlib.util
import json
import re
import subprocess
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOK, WIKI = ROOT / "book/src", ROOT / "wiki"
HELEN = ROOT / "scripts/helen.py"
CONCEPTS = ROOT / "plugins/docs-hygiene/skills/wiki-concepts/scripts/concepts.py"
SCRIPTS = sorted([*ROOT.glob("plugins/*/skills/*/scripts/*.py"),
                  *ROOT.glob(".agents/skills/move-skill-to-helen/scripts/*.py")])
# The chapter about each kind of file, and the commands of helen.py that are not kinds.
CHAPTERS = {"actions": "workflows.md", "templates": "templates.md",
            "hooks": "hooks-and-rules.md", "rules": "hooks-and-rules.md",
            "checks": "checks.md", "portals": "portals.md"}
ROW = re.compile(r"^\| (.+?) \|", re.M)
CODE = re.compile(r"`` (.+?) ``|`((?:\\`|[^`])+)`")


def load(path):
    """A script as a module. One that is run as a file is not on the path of imports."""
    specification = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(specification)
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        specification.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


def section(text, heading):
    """The text under a heading, up to the next one of its level or above."""
    level = heading.split(" ")[0]
    parts = re.split(rf"^{re.escape(heading)}$", text, maxsplit=1, flags=re.M)
    return "" if len(parts) == 1 else re.split(
        rf"^#{{1,{len(level)}}} ", parts[1], maxsplit=1, flags=re.M)[0]


def first_cells(text):
    """What is in backticks in the first cell of each row of the tables."""
    return {code for row in ROW.findall(text) for code in codes(row)}


def wrong_defaults(text, defaults):
    """The settings whose default in the table differs from the one in the code. A default
    that the table describes in words, such as "none", is not compared."""
    return [name for name, shown in re.findall(
                r"^\| `([^`]+)` \| `([^`]+)` \| ", text, re.M)
            if name in defaults
            and shown != json.dumps(defaults[name], ensure_ascii=False)]


def codes(text):
    return [one or other for one, other in CODE.findall(text)]


def script_settings(source):
    """(table, keys) that the description of a script gives its settings, or None."""
    description = ast.get_docstring(ast.parse(source)) or ""
    match = re.search(r"\[([a-z-]+)\] table of(.*?)All are optional:\n\n(.*?)(?:\n\n|\Z)",
                      description, re.S)
    if not match:
        return None
    return match[1], set(re.findall(r"^  ([a-z-]+) ", match[3], re.M))


def messages(source):
    """Every string in the code. An f-string gives one string for each part between the
    values."""
    return {node.value for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Constant) and isinstance(node.value, str)}


def unknown_messages(chapter, known):
    """The quoted messages of the tables that no string of the code has."""
    return [message for row in ROW.findall(chapter) for message in codes(row)
            for part in message.replace("\\`", "`").split("…")
            if not any(part.strip(" ;") in text for text in known)]


class BookTest(unittest.TestCase):
    def setUp(self):
        self.helen = load(HELEN)
        self.chapters = {path.name: path.read_text() for path in BOOK.glob("*.md")}

    def test_the_summary_lists_every_chapter_once(self):
        listed = re.findall(r"\]\(([^)]+)\)", self.chapters["SUMMARY.md"])
        self.assertEqual(sorted(listed), sorted(set(self.chapters) - {"SUMMARY.md"}))

    def test_the_skills_chapter_has_each_skill_under_its_plugin(self):
        for plugin in sorted((ROOT / "plugins").iterdir()):
            with self.subTest(plugin=plugin.name):
                part = section(self.chapters["skills.md"], f"## {plugin.name}")
                rows = {match[1]: match[2] for match in re.finditer(
                    r"^\| \[`([^`]+)`\]\(\S+\) \| .+? \| (.*)\|$", part, re.M)}
                self.assertEqual(rows.keys(), {
                    path.parent.name for path in plugin.glob("skills/*/SKILL.md")})
                for skill, scripts in rows.items():
                    self.assertEqual(sorted(codes(scripts)), sorted(
                        path.name for path in plugin.glob(f"skills/{skill}/scripts/*.py")))

    def test_the_skills_chapter_has_each_setting_of_a_script(self):
        found = set()
        for path in SCRIPTS:
            settings = script_settings(path.read_text())
            if settings:
                table, keys = settings
                found.add(table)
                with self.subTest(table=table):
                    self.assertTrue(keys)
                    part = section(self.chapters["skills.md"], f"### `[{table}]`")
                    self.assertEqual(keys, first_cells(part))
                    self.assertEqual(wrong_defaults(
                        part, getattr(load(path), "DEFAULTS", {})), [])
        # The scripts of these two describe their settings in another format, so
        # script_settings does not find them.
        listed = set(re.findall(r"^### `\[(.+)\]`$", self.chapters["skills.md"], re.M))
        self.assertEqual(listed - found, {"new-flake-input", "move-skill"})

    def test_each_kind_has_a_chapter_with_every_file_and_setting(self):
        self.assertEqual(CHAPTERS.keys(), self.helen.KINDS.keys())
        for name, chapter in CHAPTERS.items():
            text, kind = self.chapters[chapter], self.helen.KINDS[name]
            setup = self.helen.helen_setup(kind, ROOT)
            self.assertTrue(setup.bundles)
            for bundle, entries in setup.bundles.items():
                with self.subTest(kind=name, file=bundle):
                    settings = {}
                    for entry in entries:
                        settings.update(self.helen.split_template(setup.texts[entry])[0])
                    if name == "rules":
                        self.assertEqual(settings, {})
                        self.assertIn(f"[`{bundle}`]", section(text, "## The rules"))
                        continue
                    part = section(text, f"## `{bundle}`")
                    self.assertTrue(part)
                    self.assertLessEqual(settings.keys(), first_cells(part))
                    self.assertEqual(wrong_defaults(part, settings), [])

    def test_the_config_chapter_has_the_keys_of_every_kind(self):
        text = self.chapters["config.md"]
        sources = section(text, "## Sources")
        for kind in self.helen.KINDS.values():
            self.assertRegex(text, rf"\| `\[{kind.name}\]` \| `{kind.listing}` \|")
            # A kind without `find` comes only from helen, or from the repository itself.
            self.assertEqual(set(kind.defaults) - {kind.listing, "pins"},
                             first_cells(sources) & set(kind.defaults) if kind.find
                             else {"source", "skills"})
            self.assertEqual(wrong_defaults(sources, kind.defaults), [])
        self.assertIn('source = "here"', self.chapters["portals.md"])
        self.assertLessEqual({"skills", "source", "ref"},
                             first_cells(section(text, "## `config.toml`")))

    def test_the_commands_chapter_has_every_command_and_option(self):
        source, text = HELEN.read_text(), self.chapters["commands.md"]
        self.assertEqual(
            set(re.findall(r'(?:commands|parts)\.add_parser\(\s*"([a-z]+)"', source))
            | {"compare"}, {"list", "add", "sync", "check", "compare", "decide"})
        options = set(re.findall(r'add_argument\("(--[a-z]+)"', source))
        self.assertIn("--seen", options)
        self.assertEqual(options, {cell.split(" ")[0] for cell in first_cells(
            section(text, "## Options"))})
        for command in ("list", "sync", "add <skill>", "check"):
            self.assertIn(command, first_cells(section(text, "## For the skills")))

    def test_every_quoted_message_is_in_the_code(self):
        chapter = self.chapters["troubleshooting.md"]
        known = messages(HELEN.read_text())
        self.assertEqual(unknown_messages(chapter, known), [])
        self.assertEqual(unknown_messages("| `no lock; run … sync` | x |", known),
                         ["no lock; run … sync"])


class WikiTest(unittest.TestCase):
    def test_every_page_is_in_the_index_of_its_folder(self):
        for folder in [WIKI, *(path for path in WIKI.iterdir() if path.is_dir())]:
            index = folder / "00-INDEX.md"
            if folder.name == "concepts":
                index = WIKI / "00-INDEX.md"
            else:
                self.assertEqual((folder / "README.md").readlink(), Path(index.name))
            text = index.read_text()
            for page in folder.glob("*.md"):
                if page != index and not page.is_symlink():
                    with self.subTest(page=page):
                        self.assertIn(f"({page.relative_to(index.parent)})", text)

    def test_the_index_leads_to_every_folder(self):
        text = (WIKI / "00-INDEX.md").read_text()
        for folder in WIKI.iterdir():
            if folder.is_dir():
                self.assertRegex(text, rf"\]\({folder.name}/")

    def test_the_page_about_helen_py_names_what_is_in_it(self):
        text = (WIKI / "internals/how-helen-py-works.md").read_text()
        names = {part for code in codes(re.sub(r"```.*?```", "", text, flags=re.S))
                 if re.fullmatch(r"\w+(\.\w+)?", code) and re.search(r"[A-Z_]", code)
                 for part in code.split(".")}
        self.assertIn("load_setup", names)
        source = HELEN.read_text()
        self.assertEqual([name for name in sorted(names)
                          if not re.search(rf"\b{name}\b", source)], [])

    def test_the_concepts_are_whole_and_where_they_say(self):
        concepts = load(CONCEPTS)
        today = datetime.date.today() + datetime.timedelta(days=1)
        pages = [concepts.split_page((ROOT / name).read_text())[1]
                 for name in (concepts.RECENT, concepts.GLOSSARY)]
        self.assertTrue(pages[0])
        for entry in pages[0] + pages[1]:
            with self.subTest(term=entry.term):
                self.assertEqual(entry.problems(today), [])
                self.assertEqual(concepts.missing_paths(ROOT, entry), [])
                self.assertTrue(concepts.anchor_found(ROOT, entry))
        dates = [entry.introduced for entry in pages[0]]
        self.assertEqual(dates, sorted(dates, reverse=True))
        terms = [entry.term.casefold() for entry in pages[1]]
        self.assertEqual(terms, sorted(terms))
        self.assertFalse(set(terms) & {entry.term.casefold() for entry in pages[0]})

    def test_the_page_of_recent_concepts_is_not_too_long(self):
        result = subprocess.run(
            ["python3", str(CONCEPTS), "rotate", "--check", "--repo", str(ROOT)],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def squashed_tables(text):
    """The lines, outside code blocks, that hold a table's separator and other cells.
    That happens when a table is wrapped like text, and GitHub then shows no table."""
    found, fenced = [], False
    for number, line in enumerate(text.split("\n"), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and re.search(r"\|\s*:?-{3,}:?\s*\|", line) \
                and not re.fullmatch(r"[\s|:-]+", line):
            found.append(number)
    return found


class TableTest(unittest.TestCase):
    def test_no_table_is_wrapped_like_text(self):
        paths = [path for pattern in ("*.md", "book/src/*.md", "wiki/**/*.md",
                                      ".agents/skills/*/SKILL.md",
                                      "plugins/*/skills/*/SKILL.md")
                 for path in ROOT.glob(pattern) if not path.is_symlink()]
        self.assertGreater(len(paths), 30)
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(squashed_tables(path.read_text()), [])

    def test_a_wrapped_table_is_found(self):
        table = "   | One | Two |\n   | --- | --- |\n   | a | b |\n"
        self.assertEqual(squashed_tables(table), [])
        self.assertEqual(squashed_tables(" ".join(table.split())), [1])


def sections_without_a_sentence(text):
    """The headings of the sections that begin with a table, a block of code or a numbered
    list. A reader who skips the heading does not know what these are about."""
    found, fenced, heading = [], False, None
    for line in text.split("\n"):
        fence = line.lstrip().startswith("```")
        if not fenced and re.match(r"#{1,6} ", line):
            heading = line
        elif heading and line.strip() and not line.startswith("<!--"):
            if fence or re.match(r"\||\d+\. ", line):
                found.append(heading)
            heading = None
        if fence:
            fenced = not fenced
    return found


class SectionTest(unittest.TestCase):
    def test_every_section_begins_with_a_sentence(self):
        paths = [path for path in (ROOT / "README.md", *BOOK.rglob("*.md"),
                                   *WIKI.rglob("*.md")) if not path.is_symlink()]
        self.assertGreater(len(paths), 30)
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(sections_without_a_sentence(path.read_text()), [])

    def test_a_section_that_needs_its_heading_is_found(self):
        for start in ("| Status | Meaning |", "```sh", "1. Commit your workflow.",
                      "<!-- walkthrough: run -->\n```console"):
            with self.subTest(start=start):
                self.assertEqual(
                    sections_without_a_sentence(f"# Title\n\n## Options\n\n{start}\n"),
                    ["## Options"])

    def test_other_sections_are_left_alone(self):
        for start in ("These are the options:\n\n| Option | Meaning |",
                      "- Do all work in a worktree.", "### `--all`\n\nIt runs all."):
            with self.subTest(start=start):
                self.assertEqual(
                    sections_without_a_sentence(f"## Options\n\n{start}\n"), [])
        self.assertEqual(
            sections_without_a_sentence("Text:\n\n```sh\n# a comment\n1. x\n```\n"), [])


class ReadmeTest(unittest.TestCase):
    def test_it_names_every_plugin(self):
        text = (ROOT / "README.md").read_text()
        plugins = json.loads(
            (ROOT / ".claude-plugin/marketplace.json").read_text())["plugins"]
        for plugin in plugins:
            self.assertIn(f"`{plugin['name']}`", text)


class NoticeTest(unittest.TestCase):
    """The README, CONTRIBUTING.md, each chapter and each wiki page say near the top that an
    LLM wrote them.
    factcheck's check `portals` compares the text with `.agents/blocks/`."""

    def pages(self):
        yield "llm-notice-full", ROOT / "README.md"
        yield "llm-notice", ROOT / "CONTRIBUTING.md"
        for page in sorted([*(ROOT / "book/src").rglob("*.md"),
                            *(ROOT / "wiki").rglob("*.md")]):
            if page.name != "SUMMARY.md" and not page.is_symlink():
                yield "llm-notice", page

    def test_each_page_has_the_notice(self):
        for name, page in self.pages():
            with self.subTest(page=str(page.relative_to(ROOT))):
                lines = [line for line in page.read_text().splitlines() if line
                         and not line.startswith("_Last modified: ")]
                self.assertTrue(lines[0].startswith("# "))
                self.assertTrue(lines[1].startswith(f"<!-- block:{name} "), lines[1])

    def test_the_check_of_the_text_is_on(self):
        config = tomllib.loads((ROOT / ".agents/factcheck").read_text())
        self.assertEqual(config["portals"]["dir"], ".agents/blocks")
        for name in {name for name, _ in self.pages()}:
            self.assertTrue((ROOT / f".agents/blocks/{name}.md").is_file())


if __name__ == "__main__":
    unittest.main()
