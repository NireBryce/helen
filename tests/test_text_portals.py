"""The test cases of the text portal specification, against the reader in helen.py.

The specification is https://github.com/NireBryce/text-portals. tests/text_portals/ holds a
copy of two of its files of cases, and source.json there names the commit and the hash of
each. To update the copy, take the files from a newer commit, and write both to source.json.

helen reads portals only in markdown, so the cases for code files are left out. It compiles a
whole file and does not fill portals, so it has no copy of fill.json.
"""
import hashlib
import json
import unittest
from pathlib import Path

from tests.test_docs import HELEN, load

CASES = Path(__file__).resolve().parent / "text_portals"


def cases(name):
    data = json.loads((CASES / f"{name}.json").read_text())
    return data["version"], data["cases"]


class PortalsTest(unittest.TestCase):
    def setUp(self):
        self.helen = load(HELEN)

    def read(self, text):
        try:
            found = self.helen.portals_in(text)
        except self.helen.PortalError as error:
            return {"error": {"name": error.code, "line": error.line}}
        return {"portals": [vars(portal) for portal in
                            sorted(found.values(), key=lambda portal: portal.first)]}

    def test_reading(self):
        version, listed = cases("read")
        self.assertEqual(version, self.helen.PORTALS)
        markdown = [case for case in listed if case["format"] == "markdown"]
        self.assertGreater(len(markdown), 40)
        for case in markdown:
            with self.subTest(case=case["name"]):
                self.assertEqual(self.read(case["text"]), {
                    key: case[key] for key in ("error", "portals") if key in case})

    def test_comparing(self):
        version, listed = cases("compare")
        self.assertEqual(version, self.helen.PORTALS)
        self.assertTrue(listed)
        for case in listed:
            with self.subTest(case=case["name"]):
                self.assertEqual(self.helen.same_text(case["first"], case["second"]),
                                 case["equal"])

    def test_the_copied_files_are_unchanged(self):
        source = json.loads((CASES / "source.json").read_text())
        self.assertEqual(source["sha256"], {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in CASES.glob("*.json") if path.name != "source.json"},
            "change a case in the repository text-portals, and copy the files again")


if __name__ == "__main__":
    unittest.main()
