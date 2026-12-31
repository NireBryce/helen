#!/usr/bin/env python3
"""Keep the version of helen, and the version of each of its skills.

  stamp.py [check] [--base REF]
  stamp.py update [--base REF]
  stamp.py point

`update` adds one to the version of each skill that differs from the base, and sets its date
(`managed-files/checks/skill-stamps.py` does that part, and its docstring has the rules).
When a file that helen shares differs, it also adds one to the last number of VERSION in `scripts/helen.py`,
and sets VERSION_DATE. It can run again, and changes nothing the second time.

For a change that a repository has to act on, such as a setting that is gone, raise the
second number yourself, and set the last one to 0: 0.1.7 becomes 0.2.0. `update` leaves a
version alone that is higher already, and sets VERSION_DATE if it is still that of the base.

`check` fails when `update` would change something other than VERSION_DATE alone. CI runs
it for each pull request.
`managed-files/actions/pins.toml` does not count, because `update-pins.yml` changes it without a
person.

`point` raises the last number of VERSION by one and sets VERSION_DATE, whatever changed. It is
for a point release: a fix that goes to `main` by itself (`update-pins.yml`).

The base is `origin/experimental` without the option, and in CI the branch that the pull
request goes to. The script stops when there is no base.

Exit status: 0 when nothing has to change, 1 when something does, 2 on wrong use.
"""
import argparse
import importlib.util
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# `.agents/skills` also holds the skills for work on helen itself, which are not shared.
SKILLS = ".agents/skills/"
SHARED = ("scripts/helen.py", "plugins", SKILLS, "managed-files")
APART = ("managed-files/actions/pins.toml",)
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


stamps = load(ROOT / "managed-files/checks/skill-stamps.py")


def without_version(text):
    return VERSION.sub("", text or "")


def shared_changes(repo, base):
    """The shared files that differ from the base, apart from the version itself."""
    differing = stamps.git(repo, "diff", "--name-only", "-z", "--no-renames", base, "--",
                           *SHARED) or ""
    new = stamps.git(repo, "ls-files", "-z", "--others", "--exclude-standard", "--",
                     *SHARED) or ""
    names = sorted(set((differing + new).split("\0")) - {"", *APART})
    published = tuple(f"{SKILLS}{link.name}/" for link in repo.glob("plugins/*/skills/*"))
    names = [name for name in names
             if not name.startswith(SKILLS) or name.startswith(published)]
    if "scripts/helen.py" in names and without_version(
            stamps.git(repo, "show", f"{base}:scripts/helen.py")) == without_version(
            (repo / "scripts/helen.py").read_text()):
        names.remove("scripts/helen.py")
    return names


def numbers(text):
    """([the three numbers], date) of a helen.py, or None when it has none."""
    found = VERSION.search(text or "")
    return ([int(part) for part in found.groups()[:3]], found[4]) if found else None


def write_version(tool, text, old):
    """Write the version that comes after `old`, with the date of today."""
    new = ".".join(map(str, [*old[:2], old[2] + 1]))
    tool.write_text(VERSION.sub(
        f'VERSION = "{new}"\nVERSION_DATE = "{stamps.today().isoformat()}"', text))
    print(f"helen: version {new}")


def stamp_helen(repo, base, update):
    """What is wrong with the version of helen, or None. With `update`, it is corrected."""
    tool = repo / "scripts/helen.py"
    text = tool.read_text()
    here, before = numbers(text), numbers(stamps.git(repo, "show", f"{base}:scripts/helen.py"))
    if here is None:
        return "scripts/helen.py has no VERSION and VERSION_DATE"
    if before is None:
        return None
    today = stamps.today().isoformat()
    if here[0] > before[0]:
        if update and here[1] == before[1] != today:
            tool.write_text(text.replace(f'VERSION_DATE = "{here[1]}"',
                                         f'VERSION_DATE = "{today}"', 1))
            print(f"helen: VERSION_DATE {today}")
        return None
    changed = shared_changes(repo, base)
    if here[0] == before[0] and not changed:
        return None
    shown = ".".join(map(str, before[0]))
    if not update:
        return (f"{changed[0]} changed, and VERSION in scripts/helen.py is still {shown}"
                if here[0] == before[0] else
                f"VERSION in scripts/helen.py went back from {shown}")
    write_version(tool, text, before[0])
    return None


def point_release(repo):
    tool = repo / "scripts/helen.py"
    text = tool.read_text()
    here = numbers(text)
    if here is None:
        sys.exit("scripts/helen.py has no VERSION and VERSION_DATE")
    write_version(tool, text, here[0])
    return 0


def main():
    parser = argparse.ArgumentParser(prog="stamp.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("command", nargs="?", choices=("check", "update", "point"), default="check")
    parser.add_argument("--base", metavar="REF", help="the branch to compare with "
                        "(default: origin/experimental)")
    args = parser.parse_args()
    for name in list(os.environ):
        # A git hook exports these, and they would redirect every git call.
        if name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                    "GIT_PREFIX"):
            del os.environ[name]
    if args.command == "point":
        return point_release(ROOT)
    update, wanted = args.command == "update", args.base or "origin/experimental"
    bad = stamps.run(ROOT, update, wanted, ("plugins", ".agents/skills"))
    base = stamps.find_base(ROOT, wanted)
    problem = stamp_helen(ROOT, base, update)
    if problem:
        print(problem)
    if bad or problem:
        print("Run python3 scripts/stamp.py update, and commit what it changes")
    return 1 if bad or problem else 0


if __name__ == "__main__":
    sys.exit(main())
