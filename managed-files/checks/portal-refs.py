#!/usr/bin/env python3
#: about: fails when a file points at a part of AGENTS.md that portals removed
#: path: .agents/checks/portal_refs.py
#: text exclude = []
"""Fail when a file points at a heading that AGENTS.md does not have, or names a dropped rule.

  portal_refs.py [check]

`helen.py portals` writes AGENTS.md from portals, so a new version of helen or a change in
config.toml can remove a passage that another file points at. This script reads each Markdown
file that git tracks, and looks for two forms:
  [text](AGENTS.md#heading), [text](../AGENTS.md#heading), or [text](#heading) in AGENTS.md
      a link to a heading of AGENTS.md or CLAUDE.md, by the anchor that GitHub gives it
  `write-plainly.dates`
      in backticks, the name of a rule that `drop` of [portals] leaves out

Code blocks are not read, and neither are the files in the config folder, which helen writes or
compiles from. It changes nothing.

`exclude`, a setting, has starts of paths that are not read. To allow one line, write
`portal-refs: allow` in it.

Exit status: 0 when nothing is wrong, 1 when something is, 2 on wrong use.
"""
import html
import os
import pathlib
import re
import subprocess
import sys
import tomllib
from urllib.parse import unquote

REPO = pathlib.Path(__file__).resolve().parents[2]
EXCLUDED = tuple(@exclude@)
FOLDERS = (".helen", ".agents/.helen")
AGENT_FILES = ("AGENTS.md", "CLAUDE.md")
ALLOW_MARKER = "portal-refs: allow"
FENCE = re.compile(r"\s*(`{3,}(?!.*`)|~{3,})")
LINK = re.compile(r"\]\(\s*<?([^)\s>]*)#([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")


def outside_code(text):
    """The lines, with an empty one for each line of a code block, of an HTML comment, and
    for an allowed one."""
    fence, comment, lines = "", False, []
    for line in text.splitlines():
        mark = None if comment else FENCE.match(line)
        if mark and not fence:
            fence, line = mark[1], ""
        elif mark and mark[1].startswith(fence) and line.strip() == mark[1]:
            fence = line = ""
        # Indented by 4 or more, it is code.
        elif not fence and (comment or re.match(r" {0,3}<!--", line)):
            end = line.find("-->")
            comment, line = end < 0, "" if end < 0 else line[end + 3:]
        lines.append("" if fence or ALLOW_MARKER in line else line)
    return lines


def anchors(text):
    """The anchors that GitHub gives the headings of a Markdown file, and those of HTML."""
    lines = outside_code(text)
    found, seen, headings = set(), {}, []
    for tag in re.findall(r"<[A-Za-z][^>]*>", "\n".join(lines)):
        found.update(re.findall(r"\s(?:id|name)=[\"']([^\"']+)[\"']", tag))
    for number, line in enumerate(lines):
        # A heading can be in a list item or a quote.
        heading = re.match(r"(?:[ \t>]|[-*+] |\d+[.)] )*#{1,6}\s+(.*?)(?:\s+#+)?\s*$", line)
        if heading:
            headings.append(heading[1])
        elif re.match(r" {0,3}(=+|-+)\s*$", line) and number and lines[number - 1].strip() \
                and not re.match(r"\s*([-*+>#|]|\d+[.)])", lines[number - 1]):
            headings.append(lines[number - 1].strip())
    for heading in headings:
        # A link in a heading gives only its text, and emphasis none of its marks.
        words = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
        # What is in backticks stays as it is, so it is put aside, and emphasis can still
        # go around it.
        code = re.findall(r"`[^`]*`", words)
        words = re.sub(r"`[^`]*`", "\0", words)
        words = re.sub(r"<!--.*?-->|</?[A-Za-z][^>]*>", "", words)
        words = re.sub(r"(?<!\w)(__?)(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", words)
        words = html.unescape(words)
        for span in code:
            words = words.replace("\0", span, 1)
        slug = re.sub(r"[^\w\- ]", "", words.lower()).replace(" ", "-")
        found.add(f"{slug}-{seen[slug]}" if slug in seen else slug)
        seen[slug] = seen.get(slug, 0) + 1
    return found


def dropped_rules():
    """{<portal>.<rule>} of `drop` in [portals] of config.toml."""
    found = set()
    for folder in FOLDERS:
        config = REPO / folder / "config.toml"
        if not config.is_file():
            continue
        try:
            table = tomllib.loads(config.read_text(encoding="utf-8")).get("portals", {})
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
            print(f"cannot read {folder}/config.toml: {error}", file=sys.stderr)
            sys.exit(2)
        found |= {f"{name}.{rule}" for name, changes in table.items()
                  if isinstance(changes, dict)
                  for rule in changes.get("drop", []) if isinstance(rule, str)}
    return found


def markdown_files():
    listed = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", "--", "*.md"],
                            capture_output=True, text=True)
    if listed.returncode:
        print(f"git ls-files failed: {listed.stderr.strip()}", file=sys.stderr)
        sys.exit(2)
    for name in filter(None, listed.stdout.split("\0")):
        path = REPO / name
        skipped = tuple(f"{folder}/" for folder in FOLDERS) + EXCLUDED
        if not name.startswith(skipped) and path.is_file() and not path.is_symlink():
            yield name, path.read_text(encoding="utf-8", errors="replace")


def problems():
    known = {name: anchors((REPO / name).read_text(encoding="utf-8", errors="replace"))
             for name in AGENT_FILES if (REPO / name).is_file()}
    dropped = dropped_rules()
    for name, text in markdown_files():
        for number, line in enumerate(outside_code(text), 1):
            bare_line = re.sub(r"`[^`]*`", "", line)
            defined = re.match(r" {0,3}\[(?!\^)[^\]]+\]:[ \t]*<?([^\s>#]*)#([^\s>]+)", bare_line)
            for path, anchor in LINK.findall(bare_line) + ([defined.groups()] if defined else []):
                if "://" in path:
                    continue
                # A path that starts with / is from the top of the repository.
                folder = "" if path.startswith("/") else os.path.dirname(name)
                target = os.path.normpath(os.path.join(folder, unquote(path).lstrip("/"))) \
                    if path else name
                if target in known and unquote(anchor) not in known[target]:
                    yield f"{name}:{number}: {target} has no heading with the anchor #{anchor}"
            for rule in re.findall(r"`([\w-]+(?:\.[\w-]+)+)`", line):
                # AGENTS.md is compiled, and helen writes no dropped rule into it.
                if rule in dropped and name not in AGENT_FILES:
                    yield f"{name}:{number}: the rule {rule} is dropped in [portals]"


def main(arguments):
    if arguments not in ([], ["check"]):
        print(__doc__, file=sys.stderr)
        return 2
    found = sorted(set(problems()))
    for problem in found:
        print(problem)
    if found:
        print(f"portal_refs: {len(found)} reference(s) to correct.")
        return 1
    print("portal_refs ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
