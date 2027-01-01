"""Every skill is shaped as AGENTS.md says, and every shared one is linked."""
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

from tests.test_docs import load

ROOT = Path(__file__).resolve().parent.parent
# Skills for work on helen itself are in no plugin, and are not shared.
OWN = {"move-skill-to-helen"}
FOUND = sorted(ROOT.glob(".agents/skills/*/SKILL.md"))
SKILL_FILES = [path for path in FOUND if path.parent.name not in OWN]
OWN_SKILL_FILES = [path for path in FOUND if path.parent.name in OWN]
ALLOWED = {"name", "description", "when_to_use"}
STAMP = re.compile(r"\n\n_Version: \d+_\n_Last modified: \d{4}-\d\d-\d\d_\n\Z")


def problems(folder_name, text, shared=True):
    """What is wrong with a SKILL.md's text, one string each."""
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not match:
        return ["no frontmatter"]
    fields = dict(line.partition(": ")[::2]
                  for line in match[1].splitlines())
    found = []
    if set(fields) != ALLOWED:
        found.append(f"frontmatter keys are {sorted(fields)}")
    if fields.get("name") != folder_name:
        found.append("name is not the folder's name")
    for key, value in fields.items():
        if value[:1] in "\"'" or ": " in value or " #" in value:
            found.append(f"{key} is not a plain YAML scalar")
    if len(fields.get("description", "")) > 1024:
        found.append("description is over the spec's 1024 characters")
    if not STAMP.search(text):
        found.append("does not end with its version and date")
    if "**Form:**" not in text or "\n## Applies to\n" not in text:
        found.append("no Form line or Applies to section")
    if shared and f".helen/skills/extensions/{folder_name}.md" not in text:
        found.append("does not tell the agent to read the extension")
    return found


def loose_code(text):
    """The numbers of the steps that an unindented block of code follows."""
    helen = load(ROOT / "scripts" / "helen.py")
    lines, found = helen.lines_of(text), []
    for number, places in helen.numbered_steps(text).items():
        for _, last, _ in places:
            after = last + 1
            while after < len(lines) and not lines[after].strip():
                after += 1
            if after < len(lines) and re.match(r"`{3}|~{3}", lines[after]):
                found.append(number)
    return sorted(found)


def commands(text):
    """[(script, the rest of the command)] of each script that a skill runs."""
    text = text.replace("\\\n", " ")
    return re.findall(r"<skill>/scripts/(\w+\.py)([^\n`]*)", text)


def unknown_options(folder, text):
    """The scripts and options in a skill's commands that do not exist, one string each."""
    found = []
    for name, rest in commands(text):
        script = folder / "scripts" / name
        if not script.is_file():
            found.append(f"no script {name}")
            continue
        shown = options_of(script, *(word for word in rest.split() if word.isalpha()))
        found += [f"{name} has no {option}"
                  for option in re.findall(r"(?<!\S)--[a-z][\w-]*", rest)
                  if option not in shown]
    return found


def options_of(script, *words):
    """What `--help` prints, for the script and for the subcommand in the words."""
    def text_of(*arguments):
        return subprocess.run([sys.executable, "-B", str(script), *arguments, "--help"],
                              capture_output=True, text=True).stdout
    shown = text_of()
    for listed in re.findall(r"\{([\w,-]+)\}", shown)[:1]:
        shown += "".join(text_of(word) for word in words if word in listed.split(","))
    return shown


def unknown_skills(text, known):
    return sorted(set(re.findall(r"skills?\s+`([a-z][a-z0-9-]+)`", text)) - known)


class SkillTest(unittest.TestCase):
    def test_each_command_has_a_script_and_options_that_exist(self):
        self.assertTrue(any(commands(path.read_text()) for path in SKILL_FILES))
        for path in SKILL_FILES + OWN_SKILL_FILES:
            with self.subTest(path=path):
                self.assertEqual(unknown_options(path.parent, path.read_text()), [])
        ship = next(path.parent for path in SKILL_FILES if path.parent.name == "ship")
        self.assertEqual(unknown_options(
            ship, "`<skill>/scripts/ship.py ready 1 --head x --timeout 3`\n"
                  "`<skill>/scripts/gone.py`"),
            ["ship.py has no --head", "no script gone.py"])

    def test_each_skill_that_is_named_exists(self):
        known = {path.parent.name for path in SKILL_FILES + OWN_SKILL_FILES}
        for path in SKILL_FILES + OWN_SKILL_FILES:
            with self.subTest(path=path):
                self.assertEqual(unknown_skills(path.read_text(), known), [])
        self.assertEqual(unknown_skills("use skill `ship`, or\nskill `gone`", known), ["gone"])

    def test_there_are_skills(self):
        self.assertTrue(SKILL_FILES)

    def test_shape(self):
        for path in SKILL_FILES:
            with self.subTest(path=path):
                self.assertEqual(
                    problems(path.parent.name, path.read_text()), [])
        for path in OWN_SKILL_FILES:
            with self.subTest(path=path):
                self.assertEqual(problems(path.parent.name, path.read_text(),
                                          shared=False), [])

    def test_shape_check_catches_each_problem(self):
        good = SKILL_FILES[0].read_text()
        name = SKILL_FILES[0].parent.name
        for old, new in (
                ("---\n", ""),
                (f"name: {name}", "name: other"),
                ("description: ", "description: \""),
                ("when_to_use: ", "allowed-tools: "),
                ("**Form:**", ""),
                ("\n_Version: ", "\nVersion: "),
                (".helen/skills/extensions/", "")):
            with self.subTest(old=old):
                self.assertTrue(problems(name, good.replace(old, new)))

    def test_a_block_of_code_of_a_step_is_indented(self):
        for path in FOUND:
            with self.subTest(skill=path.parent.name):
                self.assertEqual(loose_code(path.read_text()), [])

    def test_the_indent_check_catches_a_loose_block(self):
        self.assertEqual(loose_code("1. Run:\n\n```sh\nx\n```\n"), [1])
        self.assertEqual(loose_code("1. Run:\n\n   ```sh\n   x\n   ```\n"), [])
        self.assertEqual(loose_code("1. Run.\n\nThen:\n\n```sh\nx\n```\n"), [])

    def test_each_shared_skill_is_linked_from_one_plugin(self):
        links = sorted(ROOT.glob("plugins/*/skills/*"))
        self.assertEqual(sorted(path.name for path in links),
                         [path.parent.name for path in SKILL_FILES])
        for link in links:
            with self.subTest(link=link):
                self.assertTrue(link.is_symlink())
                # Claude Code copies the target on install if it is in this repository.
                self.assertEqual(os.readlink(link), f"../../../.agents/skills/{link.name}")

    def test_claude_code_finds_each_skill(self):
        self.assertEqual((ROOT / ".claude/skills").resolve(), ROOT / ".agents/skills")

    def test_marketplace_lists_every_plugin(self):
        listed = json.loads(
            (ROOT / ".claude-plugin/marketplace.json").read_text())["plugins"]
        folders = sorted(path.name for path in (ROOT / "plugins").iterdir() if path.is_dir())
        self.assertEqual(sorted(entry["name"] for entry in listed), folders)
        for entry in listed:
            manifest = ROOT / entry["source"] / ".claude-plugin/plugin.json"
            described = json.loads(manifest.read_text())
            for key in ("name", "description"):
                self.assertEqual(described[key], entry[key])


if __name__ == "__main__":
    unittest.main()
