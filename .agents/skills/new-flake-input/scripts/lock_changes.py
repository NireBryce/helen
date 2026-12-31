#!/usr/bin/env python3
"""Show what changed in a flake.lock, and fail when more than one input did.

  lock_changes.py [--repo DIR] [--flake DIR] [--from REF] <input>

Compares flake.lock at REF (default HEAD) with the one in the working tree,
and prints one line for each input that was added, removed or moved. An
input of an input is written `tool/nixpkgs`.

--repo is any directory inside the repository to act on (default: the
current directory). --flake is the flake's directory relative to the top of
the repository. It defaults to `flake` in the [new-flake-input] table of the
repository's `.helen/config.toml` or `.agents/.helen/config.toml`, else to
the top.

Fails when:
  - an input other than <input>, or one below another input, changed;
  - <input> did not change;
  - <input> brings its own copy of an input the flake also has, such as a
    second nixpkgs. Make it follow the flake's: a misspelled name in a
    `follows` line is only a warning from Nix. --allow-copy <name> accepts
    one, for an input that must keep its own.

It reads files and git only, so it needs neither nix nor the network.
Exit status: 0; 1 on a failure above or a refusal; 2 on usage.
Python 3.11+, standard library only.
"""
import argparse
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

CONFIG_PATHS = (".helen/config.toml", ".agents/.helen/config.toml")
DEFAULTS = {"flake": "."}
LOCAL_GIT_VARIABLES = {
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
    "GIT_PREFIX", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"}


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                          text=True)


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


def inputs_of(lock):
    """{input path: what it is locked to} for every input of a lock file.

    The value is `follows <path>`, or the locked source as sorted text."""
    nodes = lock["nodes"]
    found = {}

    def visit(node_name, prefix, seen):
        for name, target in nodes[node_name].get("inputs", {}).items():
            path = f"{prefix}{name}"
            if isinstance(target, list):
                found[path] = "follows " + ("/".join(target) or "nothing")
                continue
            locked = dict(nodes[target].get("locked", {}))
            locked.pop("lastModified", None)
            found[path] = json.dumps(locked, sort_keys=True)
            if target not in seen:
                visit(target, path + "/", seen | {target})

    visit(lock["root"], "", frozenset())
    return found


def label(value):
    """A short name for a locked source."""
    if value is None:
        return "none"
    if value.startswith("follows "):
        return value
    locked = json.loads(value)
    return (locked.get("rev") or locked.get("narHash") or "unlocked")[:12]


def compare(old, new, name, allowed=()):
    """-> (lines describing the changes, problems)."""
    lines, problems = [], []
    changed = sorted(path for path in set(old) | set(new)
                     if old.get(path) != new.get(path))
    for path in changed:
        ours = path == name or path.startswith(name + "/")
        verb = ("added" if path not in old else
                "removed" if path not in new else "moved")
        lines.append(f"{verb:8}{path}  {label(old.get(path))} -> "
                     f"{label(new.get(path))}")
        if not ours:
            problems.append(f"{path} {verb} too; lock only {name}")
    if name not in changed:
        problems.append(f"{name} did not change")
    top_level = {path for path in new if "/" not in path}
    for path, value in sorted(new.items()):
        last = path.rsplit("/", 1)[-1]
        if (path.startswith(name + "/") and last in top_level
                and last not in allowed and not value.startswith("follows ")):
            problems.append(f"{path} is a second copy of {last}; set "
                            f"inputs.{path.replace('/', '.inputs.')}.follows")
    return lines, problems


def read_lock(text, where):
    try:
        lock = json.loads(text)
        lock["nodes"][lock["root"]]
    except (ValueError, KeyError, TypeError):
        sys.exit(f"refusing: {where} is not a flake lock file")
    return lock


def main(argv=None):
    parser = argparse.ArgumentParser(prog="lock_changes.py",
                                     description=__doc__.split("\n")[0])
    parser.add_argument("input", help="the input that was meant to change")
    parser.add_argument("--repo", default=".",
                        help="a directory in the repository to act on")
    parser.add_argument("--flake", metavar="DIR",
                        help="the flake's directory, from the repository's top")
    parser.add_argument("--from", dest="ref", default="HEAD", metavar="REF",
                        help="compare with the lock file here (default HEAD)")
    parser.add_argument("--allow-copy", action="append", default=[],
                        metavar="NAME", help="accept a second copy of NAME")
    args = parser.parse_args(argv)
    # A git hook exports these, and they would redirect every git call.
    for name in LOCAL_GIT_VARIABLES & set(os.environ):
        del os.environ[name]
    top = git("rev-parse", "--show-toplevel", cwd=args.repo)
    if top.returncode:
        sys.exit(f"refusing: {args.repo} is not in a git working tree")
    top = Path(top.stdout.strip())
    flake = args.flake or read_table(top, "new-flake-input", DEFAULTS)["flake"]
    lock_file = top / flake / "flake.lock"
    if not lock_file.is_file():
        sys.exit(f"refusing: no {lock_file}; name the flake's directory "
                 "with --flake")
    if git("rev-parse", "-q", "--verify", f"{args.ref}^{{commit}}",
           cwd=top).returncode:
        sys.exit(f"refusing: {args.ref!r} names no commit")
    relative = os.path.relpath(lock_file, top)
    before = git("show", f"{args.ref}:{relative}", cwd=top)
    old = ({} if before.returncode else
           inputs_of(read_lock(before.stdout, f"{relative} at {args.ref}")))
    new = inputs_of(read_lock(lock_file.read_text(), lock_file))
    if args.input not in new:
        sys.exit(f"refusing: {lock_file} has no input {args.input}")
    lines, problems = compare(old, new, args.input, args.allow_copy)
    for line in lines:
        print(line)
    for problem in problems:
        print(f"FAIL    {problem}")
    if not problems:
        print(f"ok: only {args.input} changed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
