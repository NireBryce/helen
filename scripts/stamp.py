#!/usr/bin/env python3
"""Keep the version of helen, and the version of each of its skills.

  stamp.py [check] [--base REF]
  stamp.py update [--base REF]

`update` adds one to the version of each skill that differs from the base, and sets its date
(`checks/skill-stamps.py` does that part, and its docstring has the rules). When a file that
helen shares differs, it also adds one to the last number of VERSION in `scripts/helen.py`,
and sets VERSION_DATE. It can run again, and changes nothing the second time.

For a change that a repository has to act on, such as a setting that is gone, raise the
second number yourself, and set the last one to 0: 0.1.7 becomes 0.2.0. `update` leaves a
version alone that is higher already.

`check` fails when `update` would change something. CI runs it for each pull request.
`actions/pins.toml` does not count, because `update-pins.yml` changes it without a person.

The base is `origin/main` without the option, and in CI the branch that the pull request
goes to.

Exit status: 0 when nothing has to change, 1 when something does, 2 on wrong use.
"""
import argparse
import importlib.util
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ("scripts/helen.py", "plugins", "hooks", "rules", "checks", "templates", "actions")
APART = ("actions/pins.toml",)
VERSION = re.compile(r'^VERSION = "(\d+)\.(\d+)\.(\d+)"\nVERSION_DATE = "(\d{4}-\d\d-\d\d)"$',
                     re.M)


def load(path):
    specification = importlib.util.spec_from_file_location(
        path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(specification)
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        specification.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


stamps = load(ROOT / "checks/skill-stamps.py")


def without_version(text):
    return VERSION.sub("", text or "")


def shared_changes(repo, base):
    """The shared files that differ from the base, apart from the version itself."""
    differing = stamps.git(repo, "diff", "--name-only", "-z", "--no-renames", base, "--",
                           *SHARED) or ""
    new = stamps.git(repo, "ls-files", "-z", "--others", "--exclude-standard", "--",
                     *SHARED) or ""
    names = sorted(set((differing + new).split("\0")) - {"", *APART})
    if "scripts/helen.py" in names and without_version(
            stamps.git(repo, "show", f"{base}:scripts/helen.py")) == without_version(
            (repo / "scripts/helen.py").read_text()):
        names.remove("scripts/helen.py")
    return names


def numbers(text):
    """([the three numbers], date) of a helen.py, or None when it has none."""
    found = VERSION.search(text or "")
    return ([int(part) for part in found.groups()[:3]], found[4]) if found else None


def stamp_helen(repo, base, update):
    """What is wrong with the version of helen, or None. With `update`, it is corrected."""
    tool = repo / "scripts/helen.py"
    text = tool.read_text()
    here, before = numbers(text), numbers(stamps.git(repo, "show", f"{base}:scripts/helen.py"))
    if here is None:
        return "scripts/helen.py has no VERSION and VERSION_DATE"
    if before is None or here[0] > before[0]:
        return None
    changed = shared_changes(repo, base)
    if here[0] == before[0] and not changed:
        return None
    shown = ".".join(map(str, before[0]))
    if not update:
        return (f"{changed[0]} changed, and VERSION in scripts/helen.py is still {shown}"
                if here[0] == before[0] else
                f"VERSION in scripts/helen.py went back from {shown}")
    new = ".".join(map(str, [*before[0][:2], before[0][2] + 1]))
    tool.write_text(VERSION.sub(
        f'VERSION = "{new}"\nVERSION_DATE = "{stamps.today().isoformat()}"', text))
    print(f"helen: version {new}")
    return None


def main():
    parser = argparse.ArgumentParser(prog="stamp.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("command", nargs="?", choices=("check", "update"), default="check")
    parser.add_argument("--base", metavar="REF", help="the branch to compare with "
                        "(default: origin/main)")
    args = parser.parse_args()
    for name in list(os.environ):
        # A git hook exports these, and they would redirect every git call.
        if name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                    "GIT_PREFIX"):
            del os.environ[name]
    update, wanted = args.command == "update", args.base
    in_ci = os.environ.get("GITHUB_ACTIONS") == "true"
    if wanted is None and not in_ci:
        wanted = "origin/main"
    bad = stamps.run(ROOT, update, wanted, ("plugins", ".agents/skills"))
    base = stamps.find_base(ROOT, wanted)
    problem = stamp_helen(ROOT, base, update) if base else None
    if problem:
        print(problem)
    if bad or problem:
        print("Run python3 scripts/stamp.py update, and commit what it changes")
    return 1 if bad or problem else 0


if __name__ == "__main__":
    sys.exit(main())
