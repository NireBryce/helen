#!/usr/bin/env python3
"""List where a repository cites a step of a skill by its number.

  step_refs.py [--repo DIR] <skill>

A shared skill can number its steps differently from the copy it replaces. A
citation of the old number then names a real step that says something else, and
no check for broken links finds it.

It prints each line of a tracked file that has a step number ("step 2", "steps
3-4", "step-0") when the skill's name is on that line or at most two lines away.
Read each one: it can be about another skill that is named nearby. The skill's
own text, the old copy, the synced one and the compiled one, is not searched, and
its extension is searched whole.

--repo is any directory inside the repository (default: the current directory).

Exit status: 0 when it printed a line; 1 when there is none; 2 on usage or a
refusal. Python 3.11+, standard library only.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

STEP = re.compile(r"\bsteps?[ -]\d+", re.I)
NEAR = 2


def citations(text, skill, whole=False):
    """[(line number, line)]. A step number that wraps onto the next line
    ("step\\n0") counts for the line it starts on."""
    name = re.compile(rf"(?<![\w-]){re.escape(skill)}(?![\w-])", re.I)
    # Not splitlines(), which also ends a line at a form feed and others.
    lines = text.split("\n")
    named = {number for number, line in enumerate(lines) if name.search(line)}
    found = []
    for number, line in enumerate(lines):
        following = lines[number + 1] if number + 1 < len(lines) else ""
        # A comment's marker comes between the two halves.
        wrapped = re.search(r"\bsteps?$", line.rstrip(), re.I) \
            and re.match(r"[\s#/*>-]*\d+", following)
        if not STEP.search(line) and not wrapped:
            continue
        if whole or any(near in named for near in
                        range(number - NEAR, number + NEAR + 1)):
            found.append((number + 1, line.strip()))
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(prog="step_refs.py",
                                     description=__doc__.split("\n")[0])
    parser.add_argument("--repo", default=".",
                        help="a directory in the repository to search")
    parser.add_argument("skill")
    args = parser.parse_args(argv)
    # A git hook exports these, and they would redirect every git call.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                 "GIT_COMMON_DIR", "GIT_PREFIX"):
        os.environ.pop(name, None)
    git = ["git", "-C", args.repo]
    top = subprocess.run([*git, "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True)
    if top.returncode:
        parser.error(f"{args.repo} is not in a git working tree")
    top = Path(top.stdout.rstrip("\n"))
    listed = subprocess.run(["git", "-C", str(top), "ls-files", "-z"],
                            capture_output=True, text=True, check=True)
    count = 0
    for name in filter(None, listed.stdout.split("\0")):
        path = top / name
        if f"/skills/{args.skill}/" in f"/{name}" \
                or f"/skills/remote/{args.skill}/" in f"/{name}" \
                or f"/skills/compiled/{args.skill}/" in f"/{name}" \
                or path.is_symlink() or not path.is_file():
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        extension = name.endswith(f"/extensions/{args.skill}.md")
        for number, line in citations(text, args.skill, extension):
            print(f"{name}:{number}: {line[:200]}")
            count += 1
    return 0 if count else 1


if __name__ == "__main__":
    sys.exit(main())
