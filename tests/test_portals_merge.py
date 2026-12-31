"""The merge of `helen.py portals`, on generated rules: what becomes of a text that a repository
replaces or drops when helen's changes, for many texts that nobody thought of."""
import random
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

from tests.test_docs import HELEN, load

WORDS = ["write", "absolute", "dates", "name", "each", "variable", "for", "what", "it",
         "holds", "in", "every", "page", "of", "the", "docs", "and", "say", "who", "acts"]
ROUNDS = 150


def sentence(chance):
    return " ".join(chance.choice(WORDS) for _ in range(chance.randint(4, 14))) + "."


def rule(chance):
    """A rule of one to four list items and paragraphs."""
    parts = [("- " if chance.random() < 0.6 else "") + sentence(chance)
             for _ in range(chance.randint(1, 4))]
    return "\n\n".join(parts) + "\n"


def rewrapped(chance, text):
    width = chance.randint(12, 30)
    return "\n\n".join(textwrap.fill(part, width, subsequent_indent="  " if part[:2] == "- "
                                      else "") for part in text.strip().split("\n\n")) + "\n"


def reworded(chance, text):
    words = text.split(" ")
    words[chance.randrange(len(words))] += "x"
    return " ".join(words)


def appended(chance, text):
    return text + "\n" + "- " + sentence(chance) + "\n"


def prepended(chance, text):
    return "- " + sentence(chance) + "\n\n" + text


def replaced(chance, text):
    return "- zzz " + sentence(chance) + "\n"


HELENS = {"same": lambda chance, text: text, "rewrap": rewrapped, "reword": reworded}
HERES = {"replace": replaced, "append": appended, "prepend": prepended, "rewrap": rewrapped,
         "drop": lambda chance, text: None}
# (what helen did, what the repository did): what becomes of it. "kept" is the text here
# without a finding, "helen" is helen's text without one, and "carried" helen's text with the
# addition of the repository.
EXPECTED = {
    **{(helen, here): "kept" for helen in ("same", "rewrap")
       for here in ("replace", "append", "prepend", "drop", "rewrap")},
    ("reword", "replace"): "finding",
    ("reword", "append"): "carried",
    ("reword", "prepend"): "carried",
    ("reword", "drop"): "finding",
    # Not the lines of the base, so helen does not delete it.
    ("reword", "rewrap"): "finding",
}


class Rules:
    """As much of `Portals` as `judged` reads."""

    def __init__(self, helen, here):
        self.helen, self.here = helen, here

    def overrides(self):
        return {"style.dates": self.here}

    def giver(self, name):
        return "helen"

    def helen_text(self, name, rendered=False):
        return self.helen


class MergeTest(unittest.TestCase):
    def setUp(self):
        self.helen = load(HELEN)

    def outcome(self, base, helen_now, here):
        """What a sync does with a rule that had no finding at the last one."""
        side = self.helen.merged(here, base, helen_now)[0] if here is not None else None
        if side:
            return side
        known = {"style.dates": {"helen": self.helen.meaning_digest(base),
                                 "here": self.helen.meaning_digest(here or ""),
                                 "open": "", "decision": ""}}
        found = self.helen.judged(Rules(helen_now, here), known, {}, lambda name: {})
        return "finding" if found["style.dates"]["open"] else "kept"

    def test_each_pair_of_changes(self):
        for seed in range(ROUNDS):
            chance = random.Random(seed)
            base = rule(chance)
            for (helens, heres), expected in EXPECTED.items():
                helen_now = HELENS[helens](chance, base)
                here = HERES[heres](chance, base)
                # A short text can be too short to wrap differently.
                wanted = "helen" if (helens, heres) == ("reword", "rewrap") and here == base \
                    else expected
                with self.subTest(seed=seed, helen=helens, here=heres):
                    self.assertEqual(self.outcome(base, helen_now, here), wanted,
                                     f"base {base!r}\nhelen {helen_now!r}\nhere {here!r}")

    def test_git_merges_a_carried_addition_the_same_way(self):
        """`git merge-file` as a second opinion, with one paragraph on each line. It has no
        conflict when helen changed a paragraph that does not touch the addition."""
        for seed in range(ROUNDS // 3):
            chance = random.Random(seed)
            first, last = sentence(chance), sentence(chance)
            base = f"{first}\n\n{last}\n"
            helen_now = f"{reworded(chance, first)}\n\n{last}\n"
            here = appended(chance, base)
            with tempfile.TemporaryDirectory() as folder, self.subTest(seed=seed):
                files = []
                for name, text in (("here", here), ("base", base), ("helen", helen_now)):
                    path = Path(folder) / name
                    path.write_text("".join(f"{key}\n" for key in
                                            self.helen.paragraph_texts(text)))
                    files.append(str(path))
                done = subprocess.run(["git", "merge-file", "-p", "--diff3", *files],
                                      capture_output=True, text=True, cwd=folder)
                self.assertEqual(done.returncode, 0, done.stdout)
                self.assertEqual(done.stdout.splitlines(), self.helen.paragraph_texts(
                    self.helen.carried(here, base, helen_now)))

    def test_a_renamed_rule_is_found_wherever_it_went(self):
        for seed in range(ROUNDS):
            chance = random.Random(seed)
            text = rule(chance)
            old = f"<!-- block:style.dates -->\n{text}<!-- /block:style.dates -->\n"
            for where in ("style", "other"):
                moved = rewrapped(chance, text)
                new = {"style": "", "other": ""}
                new[where] = (f"<!-- block:{where}.days -->\n{moved}"
                              f"<!-- /block:{where}.days -->\n")
                with self.subTest(seed=seed, where=where):
                    self.assertEqual(
                        self.helen.renamed(new, {"style": old}, {}, "style.dates"),
                        (f"{where}.days", True))


if __name__ == "__main__":
    unittest.main()
