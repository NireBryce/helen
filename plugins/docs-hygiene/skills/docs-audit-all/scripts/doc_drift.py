#!/usr/bin/env python3
"""Rank docs by the changes to the files that they cite.

  doc_drift.py [--top N] [--json] [--repo DIR]

This says where an audit of the docs can start. For each doc it takes the date of its
`_Last modified: YYYY-MM-DD_` line, or of its last commit. It collects the files that the
doc cites in backticks or links, and finds the ones that changed after that date.

The score of a doc is the sum over these files of 1 / (number of docs that cite the file).
A file that only this doc cites counts as 1. A file that many docs cite, such as the list
of all recipes, counts for little, because most changes to it have nothing to do with the
doc. These do not count:
  - a commit that also changed the doc, because its author had the change in mind;
  - a folder, because a change in it is often not about the doc;
  - another doc.

A doc that cites folders and no file, such as an index, is the exception, because nothing
else could show that it is out of date. For it, a folder counts as a file does, and it has
changed when a file in it has.

A doc with a high score is not always wrong, and one with 0 is not always right.

It only reports. --json prints every doc, the highest score first, for another program.
--repo is any directory in the checkout (default: the current one).
docscope.py, beside it, says which docs there are and which settings change that.

Exit status: 0; 1 on a refusal; 2 on usage. Python 3.11+, standard library only.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

sys.dont_write_bytecode = True      # a copy of a skill holds no other files
import docscope  # noqa: E402


def change_log(root):
    """{path: {commit: date}} for every file that git ever had."""
    # No path has a NUL, so a line that starts with one is a commit. quotePath=off,
    # because git writes a letter such as an umlaut as a number otherwise.
    log = docscope.git(root, "-c", "core.quotePath=off", "log",
                       "--no-show-signature", "--format=%x00%H %cs", "--name-only", "--no-renames")
    history = defaultdict(dict)
    sha = date = None
    for line in log.split("\n"):
        if line.startswith("\0"):
            sha, date = line[1:].split()
        elif line and sha:
            history[line][sha] = date
    return history


def add_folders(history, folders):
    """Give each folder the commits of the files in it, without the docs."""
    found = {folder: {} for folder in folders}
    for path, commits in history.items():
        if not path.endswith(".md"):
            for parent in map(str, PurePosixPath(path).parents):
                if parent in found:
                    found[parent].update(commits)
    history.update(found)


def rank(root):
    root = Path(root)
    index = docscope.Index(root)
    history = change_log(root)
    dates, cites, folders = {}, {}, {}
    for rel in docscope.docs(root):
        if (root / rel).is_symlink():
            continue
        date, source = docscope.last_modified(root, rel)
        if date:
            dates[rel] = date, source
            cited = docscope.cited((root / rel).read_text(errors="replace"), index)
            cites[rel] = {path for path in cited
                          if path in index.files and not path.endswith(".md")}
            folders[rel] = cited & index.dirs
    citing = Counter(path for paths in (*cites.values(), *folders.values())
                     for path in paths)
    for rel in cites:
        cites[rel] = cites[rel] or folders[rel]
    add_folders(history, set().union(*folders.values()))

    rows = []
    for rel, (date, source) in dates.items():
        # Somebody who changed the doc in the same commit had the change in mind.
        commits = {path: {sha for sha, day in history[path].items()
                          if day > date and sha not in history[rel]}
                   for path in cites[rel] if path in history}
        changed = sorted((path for path in commits if commits[path]),
                         key=lambda path: (citing[path], -len(commits[path]), path))
        rows.append(dict(doc=rel, date=date, src=source, cited=len(cites[rel]),
                         score=round(sum(1 / citing[path] for path in changed), 2),
                         commits=len(set().union(*commits.values())),
                         top=[(path, len(commits[path])) for path in changed[:3]]))
    rows.sort(key=lambda row: (-row["score"], -row["commits"], row["doc"]))
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(prog="doc_drift.py",
                                 description=__doc__.split("\n")[0])
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--json", action="store_true",
                        help="print every doc as JSON, for another program")
    parser.add_argument("--repo", default=".", help="a directory in the checkout")
    args = parser.parse_args(argv)
    rows = rank(docscope.top_of(args.repo))
    if args.json:
        print(json.dumps(rows))
        return 0
    print(f"{'score':>6} {'commits':>7} {'cited':>5}  {'modified':<12} "
          "doc  [what changed, with its commits]")
    for row in rows[:args.top]:
        mark = "" if row["src"] == "line" else "*"
        top = ", ".join(f"{path} ({count})" for path, count in row["top"])
        print(f"{row['score']:>6.2f} {row['commits']:>7} {row['cited']:>5}  "
              f"{row['date'] + mark:<12} {row['doc']}  [{top}]")
    print(f"\n{min(args.top, len(rows))} of {len(rows)} docs; * = date from last "
          "git commit (no `_Last modified:_` line); *.md changes not counted.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
