#!/usr/bin/env python3
"""Rank docs by how much changed in the files that they cite.

  doc_drift.py [--top N] [--json] [--repo DIR]

This says where an audit of the docs can start. For each doc it takes the date of its
`_Last modified: YYYY-MM-DD_` line, or of its last commit. It collects the paths that
the doc cites in backticks or links, and counts the commits that touched them after
that date. A change to another doc does not count, and neither does a directory near
the top of the repository, such as `src/lib`, because everything changes that.

It only reports. --json prints every doc, the most changed first, for another program.
--repo is any directory in the checkout (default: the current one).
docscope.py, beside it, says which docs there are and which settings change that.

Exit status: 0; 1 on a refusal; 2 on usage. Python 3.11+, standard library only.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True      # a copy of a skill holds no other files
import docscope  # noqa: E402

MIN_DIR_DEPTH = 3


def change_log(root):
    """{path: sorted [(date, sha)]} for every non-doc file ever touched."""
    # No path has a NUL, so a line that starts with one is a commit. quotePath=off,
    # because git writes a letter such as an umlaut as a number otherwise.
    log = docscope.git(root, "-c", "core.quotePath=off", "log",
                       "--format=%x00%H %cs", "--name-only", "--no-renames")
    history = defaultdict(set)
    sha = date = None
    for line in log.split("\n"):
        if line.startswith("\0"):
            sha, date = line[1:].split()
        elif line and sha and not line.endswith(".md"):
            history[line].add((date, sha))
    return history


def commits_after(history, path, date, dir_files):
    """The commits that touched `path`, a file or a directory, after `date`."""
    return {sha for file_name in dir_files(path)
            for commit_date, sha in history.get(file_name, ()) if commit_date > date}


def rank(root):
    root = Path(root)
    index = docscope.Index(root)
    history = change_log(root)
    by_dir = defaultdict(list)
    for file_name in history:
        parts = file_name.split("/")
        for depth in range(1, len(parts)):
            by_dir["/".join(parts[:depth])].append(file_name)

    def dir_files(path):
        return by_dir[path] if path in index.dirs else [path]

    rows = []
    for rel in docscope.docs(root):
        if (root / rel).is_symlink():
            continue
        date, source = docscope.last_modified(root, rel)
        if not date:
            continue
        paths = docscope.cited((root / rel).read_text(errors="replace"), index)
        # Directories shallower than MIN_DIR_DEPTH (flake/modules) are
        # "everything changed", not a signal about this doc.
        paths = {path for path in paths if path != rel and not path.endswith(".md")
                 and (path in index.files or path.count("/") + 1 >= MIN_DIR_DEPTH)}
        commits = {path: commits_after(history, path, date, dir_files) for path in paths}
        most_changed = sorted(paths, key=lambda path: (-len(commits[path]), path))[:3]
        rows.append(dict(doc=rel, date=date, src=source, cited=len(paths),
                         commits=len(set().union(*commits.values())),
                         top=[(path, len(commits[path])) for path in most_changed
                              if commits[path]]))
    rows.sort(key=lambda row: (-row["commits"], -row["cited"], row["doc"]))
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
    print(f"{'commits':>7} {'cited':>5}  {'modified':<12} doc  [most-changed cited paths]")
    for row in rows[:args.top]:
        mark = "" if row["src"] == "line" else "*"
        top = ", ".join(f"{path} ({count})" for path, count in row["top"])
        print(f"{row['commits']:>7} {row['cited']:>5}  {row['date'] + mark:<12} "
              f"{row['doc']}  [{top}]")
    print(f"\n{min(args.top, len(rows))} of {len(rows)} docs; * = date from last "
          "git commit (no `_Last modified:_` line); *.md changes not counted.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
