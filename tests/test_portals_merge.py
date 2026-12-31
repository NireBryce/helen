"""The merge of `helen.py portals`, on generated rules: what becomes of a text that a repository
replaces or drops when helen's changes, for many texts that nobody thought of."""
import random
import textwrap
import unittest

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


def replaced(chance, text):
    return "- zzz " + sentence(chance) + "\n"


HELENS = {"same": lambda chance, text: text, "rewrap": rewrapped, "reword": reworded}
HERES = {"replace": replaced, "append": appended, "rewrap": rewrapped,
         "drop": lambda chance, text: None}
# (what helen did, what the repository did): what becomes of it. "kept" is the text here
# without a finding, "helen" is helen's text without one.
EXPECTED = {
    **{(helen, here): "kept" for helen in ("same", "rewrap")
       for here in ("replace", "append", "drop", "rewrap")},
    ("reword", "replace"): "finding",
    ("reword", "append"): "finding",
    ("reword", "drop"): "finding",
    ("reword", "rewrap"): "helen",
}


class Rules:
    """As much of `Portals` as `judged` reads."""

    def __init__(self, helen, here):
        self.helen, self.here = helen, here

    def overrides(self):
        return {"style.dates": self.here}

    def helen_text(self, name, rendered=False):
        return self.helen


class MergeTest(unittest.TestCase):
    def setUp(self):
        self.helen = load(HELEN)

    def outcome(self, base, helen_now, here):
        """What a sync does with a rule that had no finding at the last one."""
        if here is not None and self.helen.merged(here, base, helen_now)[0] == "helen":
            return "helen"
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
                with self.subTest(seed=seed, helen=helens, here=heres):
                    self.assertEqual(self.outcome(base, helen_now, here), expected,
                                     f"base {base!r}\nhelen {helen_now!r}\nhere {here!r}")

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
