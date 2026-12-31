#!/usr/bin/env python3
"""Rank the sections of a wiki that read like the story of a finished problem.

  history_candidates.py [--repo DIR] [--min N] [--page PAGE]

It prints a list and changes nothing. The words of a section cannot say whether it
has to move. The test is whether a reader needs it to understand how something works
today, or only to understand how it came to be, and only the second kind moves. A
section full of dates and past tense can still explain how something works today,
so expect most of the list to be wrong, and read each section.

Each section under a heading of level 2 or deeper gets a score. Phrases about
something finished ("superseded", "used to") raise it, and phrases about the present
("still applies", "currently") lower it. A heading that says "(historical)" or
"done" counts most. For each one it prints the score, the place, the page it would
move to, and the phrases it found.

--min hides lower scores (default: 1). --page reads one page only, by its path from
the top of the repository. --repo is any directory in the checkout (default: the
current directory).

Settings come from the [wiki-history-sweep] table of `.helen/config.toml` or
`.agents/.helen/config.toml` in the repository. All are optional:

  wiki       the directory of the wiki; default: "wiki"
  skip       pages to leave out, as patterns; default: ["*-for-agents.md",
             "*-history.md"]
  companion  pages whose history goes in a page of their own beside them,
             `<page>-history.md`, as patterns; default: ["*"]. For any other page
             the list says that a person has to choose

A pattern is compared with the end of a page's path, and `*` stays inside one
directory: `*-log.md` is a page in any directory, and `topics/*` is a page directly
in a directory `topics`.

Exit status: 0; 1 on a refusal; 2 on usage. Python 3.11+, standard library only.
"""
import argparse
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath

CONFIG_PATHS = (".helen/config.toml", ".agents/.helen/config.toml")
DEFAULTS = {"wiki": "wiki", "skip": ["*-for-agents.md", "*-history.md"],
            "companion": ["*"]}

# Phrases that suggest a section is about something finished. The weight is
# higher for a phrase that is rare in text about a current setting. A
# "(historical)" label is almost certain, and a bare date counts for
# little, because a wiki often dates what it has verified.
MARKERS = [
    (5, 'self-labelled historical', re.compile(r'\(historical\)', re.I)),
    (4, 'retired', re.compile(r'\bretired\b', re.I)),
    (4, 'superseded', re.compile(r'\bsuperseded\b', re.I)),
    (3, 'no longer X', re.compile(
        r'\bno longer (?:in use|used|needed|applies|exists)\b', re.I)),
    (2, 'used to', re.compile(r'\bused to\b', re.I)),
    (2, 'since removed', re.compile(r'\bsince (?:removed|deleted|dropped)\b', re.I)),
    (2, 'was removed', re.compile(r'\bwas removed\b', re.I)),
    (2, 'the original plan', re.compile(
        r'\bthe original (?:plan|design|constraint|shape)\b', re.I)),
    (1, 'now has its own', re.compile(r'\bnow (?:has|have|its own|each)\b', re.I)),
    (1, 'dated', re.compile(r'20\d{2}-\d{2}-\d{2}')),
]

# A heading that says the work is finished. KEEPERS is not subtracted for
# these, because in a section titled "... (historical)" or "3. Done -- ..."
# the words "confirmed live" describe the finished work.
CONCLUSIVE = [
    (6, 'heading: historical', re.compile(r'\(historical\)', re.I)),
    (6, 'heading: retired', re.compile(r'^\s*retired\b', re.I)),
    (6, 'heading: Done', re.compile(r'^\s*\d+\.\s*Done\b', re.I)),
    # A heading that says so only at its end ("... -- done").
    (6, 'heading: ends done', re.compile(r'[-—:,]\s*done\.?\s*$', re.I)),
]

# Phrases that suggest the paragraph explains a current setting. They lower
# the score, because a section stays on its page when there is doubt.
KEEPERS = [
    (3, 'still applies', re.compile(
        r'\bstill (?:live|applies|true|the case|relevant)\b', re.I)),
    (3, 'confirmed live', re.compile(r'\bconfirmed live\b', re.I)),
    (2, 'the fix is', re.compile(r'\bthe fix is\b', re.I)),
    (2, 'still open', re.compile(r'\bstill open\b', re.I)),
    (2, 'currently', re.compile(r'\bcurrently\b', re.I)),
]

HEADING = re.compile(r'^(##+) (.+)$', re.M)
# A block of code, to its end or to the end of the page. A `##` in it is a comment. With
# another backtick on its first line it is inline code, as in ```x```.
CODE_BLOCK = re.compile(r'^ {0,3}(`{3,}(?![^\n]*`)|~{3,}).*?(?:^ {0,3}\1[`~]*[ \t]*$|\Z)', re.M | re.S)


def read_table(top, name, defaults):
    """The settings of one skill: `defaults`, changed by its table in the repository's
    config. Other skills' scripts have a copy; helen's tests/test_copies.py fails when they
    differ."""
    found = [Path(top) / path for path in CONFIG_PATHS if (Path(top) / path).is_file()]
    if len(found) > 1:
        sys.exit(f"refusing: both {found[0]} and {found[1]} exist; keep one")
    table = {}
    if found:
        try:
            table = tomllib.loads(found[0].read_text()).get(name, {})
        except (OSError, ValueError) as error:
            sys.exit(f"refusing: cannot read {found[0]}: {error}")
    if not isinstance(table, dict) or set(table) - set(defaults):
        sys.exit(f"refusing: [{name}] in {found[0]} takes only " + ", ".join(defaults))
    for key, value in table.items():
        if type(value) is not type(defaults[key]) or (
                isinstance(value, list)
                and not all(isinstance(item, str) for item in value)):
            sys.exit(f"refusing: {key} in {found[0]} has the wrong type")
    return {**defaults, **table}


def matches(page, patterns):
    return any(PurePosixPath(page).match(pattern) for pattern in patterns)


def sections(text):
    """(heading, body, start_line) per `##`-or-deeper section. The preamble
    before the first heading is not a section and is never a candidate to
    move."""
    code = [block.span() for block in CODE_BLOCK.finditer(text)]
    marks = [mark for mark in HEADING.finditer(text)
             if not any(start <= mark.start() < end for start, end in code)]
    for index, mark in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(text)
        yield mark.group(2).strip(), text[mark.start():end], text[:mark.start()].count('\n') + 1


def score(heading, body):
    hits, total = [], 0
    for weight, label, rx in MARKERS:
        hit_count = len(rx.findall(body))
        if hit_count:
            total += weight * min(hit_count, 3)
            hits.append(label)
        if rx.search(heading):
            total += weight
    conclusive = False
    for weight, label, rx in CONCLUSIVE:
        if rx.search(heading):
            total += weight
            hits.append(label)
            conclusive = True
    if not conclusive:
        for weight, label, rx in KEEPERS:
            if rx.search(body):
                total -= weight
                hits.append('-' + label)
    return max(total, 0), hits


def main(argv=None):
    parser = argparse.ArgumentParser(prog="history_candidates.py",
                                     description=__doc__.split("\n")[0])
    parser.add_argument("--repo", default=".",
                        help="a directory in the checkout that holds the wiki")
    parser.add_argument("--min", type=int, default=1,
                        help="the lowest score to print")
    parser.add_argument("--page", help="read this page only")
    args = parser.parse_args(argv)
    # A git hook exports these, and they would redirect every git call.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                 "GIT_COMMON_DIR", "GIT_PREFIX"):
        os.environ.pop(name, None)
    result = subprocess.run(["git", "-C", args.repo, "rev-parse",
                             "--show-toplevel"], capture_output=True, text=True)
    if result.returncode:
        sys.exit(f"refusing: {args.repo} is not in a git working tree")
    top = Path(result.stdout.rstrip("\n"))
    settings = read_table(top, "wiki-history-sweep", DEFAULTS)
    if args.page:
        pages = [args.page]
        if not (top / args.page).is_file():
            parser.error(f"there is no page {args.page} in {top}")
    else:
        if not (top / settings["wiki"]).is_dir():
            sys.exit(f"refusing: there is no directory {settings['wiki']} in "
                     f"{top}; set `wiki` in [wiki-history-sweep]")
        pages = [page for page in sorted(
            path.relative_to(top).as_posix()
            for path in (top / settings["wiki"]).rglob("*.md")
            if not path.is_symlink())       # a link is another name of a page
            if not matches(page, settings["skip"])]
    rows = []
    for page in pages:
        for heading, body, line in sections((top / page).read_text()):
            if heading in ("Contents", "See also"):
                continue
            total, hits = score(heading, body)
            if total >= args.min:
                rows.append((total, page, line, heading, body.count("\n"), hits))
    rows.sort(key=lambda row: -row[0])
    if not rows:
        print("no candidate sections")
        return 0
    for total, page, line, heading, lines, hits in rows:
        where = "no page of its own: ask where it goes"
        if matches(page, settings["companion"]):
            companion = Path(page).with_name(Path(page).stem + "-history.md")
            where = companion.name + (
                "" if (top / companion).exists() else " (would be new)")
        print(f"[{total:>2}] {page}:{line}  ({lines} lines)  -> {where}")
        print(f"     {heading}")
        print(f"     markers: {', '.join(sorted(set(hits))) or '-'}")
    print(f"\n{len(rows)} candidate sections. Most of them have to stay: read each "
          "one, and ask\nwhether a reader needs it to understand how something "
          "works today.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
