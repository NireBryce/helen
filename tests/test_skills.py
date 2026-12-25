"""Every skill is shaped as AGENTS.md says, and every shared one is linked."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_FILES = sorted(ROOT.glob("plugins/*/skills/*/SKILL.md"))
# Skills for work on helen itself are real directories, not links to a plugin.
OWN_SKILL_FILES = sorted(path for path in ROOT.glob(".agents/skills/*/SKILL.md")
                         if not path.parent.is_symlink())
ALLOWED = {"name", "description", "when_to_use"}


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
    if "**Form:**" not in text or "\n## Applies to\n" not in text:
        found.append("no Form line or Applies to section")
    if shared and f".helen/skills/extensions/{folder_name}.md" not in text:
        found.append("does not tell the agent to read the extension")
    return found


class SkillTest(unittest.TestCase):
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

    def test_no_skill_of_helens_own_hides_a_shared_one(self):
        own = {path.parent.name for path in OWN_SKILL_FILES}
        self.assertFalse(own & {path.parent.name for path in SKILL_FILES})

    def test_shape_check_catches_each_problem(self):
        good = SKILL_FILES[0].read_text()
        name = SKILL_FILES[0].parent.name
        for old, new in (
                ("---\n", ""),
                (f"name: {name}", "name: other"),
                ("description: ", "description: \""),
                ("when_to_use: ", "allowed-tools: "),
                ("**Form:**", ""),
                (".helen/skills/extensions/", "")):
            with self.subTest(old=old):
                self.assertTrue(problems(name, good.replace(old, new)))

    def test_each_skill_is_linked_for_a_session_started_here(self):
        links = {path.name: path.resolve()
                 for path in (ROOT / ".claude/skills").iterdir()
                 if path.is_symlink()}
        self.assertEqual(links, {path.parent.name: path.parent
                                 for path in SKILL_FILES})

    def test_marketplace_lists_every_plugin(self):
        listed = json.loads(
            (ROOT / ".claude-plugin/marketplace.json").read_text())["plugins"]
        folders = sorted(path.name for path in (ROOT / "plugins").iterdir())
        self.assertEqual(sorted(entry["name"] for entry in listed), folders)
        for entry in listed:
            manifest = ROOT / entry["source"] / ".claude-plugin/plugin.json"
            described = json.loads(manifest.read_text())
            for key in ("name", "description"):
                self.assertEqual(described[key], entry[key])


if __name__ == "__main__":
    unittest.main()
