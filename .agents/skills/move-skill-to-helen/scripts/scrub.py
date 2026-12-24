#!/usr/bin/env python3
"""Find what must not reach a public repository in files that will.

  scrub.py --source REPO [--] <path>...

<path> is a file, a directory (every file in it), or `-` for standard input,
which suits a commit message or a PR body.

The names to look for are the source repository's own, so they are listed
there and never here: the `private` list in the [move-skill] table of its
`.helen/config.toml` or `.agents/.helen/config.toml`.

  [move-skill]
  private = ["myhost", "myaccount", "mytailnet"]

The script refuses to run without that list, because a pass would then say
nothing about names. An entry matches as a whole word, in any letter case.

PRIVATE lines fail the run: a listed name; an email address, except at
example.*, *.invalid, the noreply addresses and `git@`; a home directory other than a
placeholder; an IP address other than a loopback, unspecified or documentation
one; a Tailscale network name; the start of a private key.

LOCAL lines do not fail it. They mark text that often belongs in the source
repository's extension: a lesson number such as `§12`, a `just` recipe, a
path under wiki/, book/ or _loose-ends/, an issue or PR number, a date. Read each
one and decide.

A line that has to hold such text is marked `scrub: allow`. That accepts
everything on the line except a listed name.

Exit status: 0; 1 on a PRIVATE line or a refusal; 2 on usage.
Python 3.11+, standard library only.
"""
import argparse
import ipaddress
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

CONFIG_PATHS = (".helen/config.toml", ".agents/.helen/config.toml")
ALLOW = "scrub: allow"
EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
EMAIL_ALLOWED = re.compile(r"(^|\.)(example(\.\w+)?|invalid)$|noreply", re.I)
HOME = re.compile(r"/(?:home|Users)/([A-Za-z0-9_.-]+)")
HOME_ALLOWED = {"user", "you", "me", "name", "username", "runner"}
IPV4 = re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?![\w.]*\d)")
IPV6 = re.compile(r"(?<![\w:])[0-9a-fA-F]{0,4}(?::[0-9a-fA-F]{0,4}){2,7}(?![\w:])")
DOCUMENTATION = [ipaddress.ip_network(block) for block in (
    "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32")]
TAILNET = re.compile(r"[\w.-]*\.ts\.net\b", re.I)
PRIVATE_KEY = re.compile(r"BEGIN [A-Z ]*PRIVATE KEY|AGE-SECRET-KEY-")  # scrub: allow
LOCAL = (
    ("lesson number", re.compile(r"§+\s*\d+")),
    ("recipe", re.compile(r"\bjust [a-z][\w-]*(?=[^`\n]*`)")),
    ("path of one repository",
     re.compile(r"(?<![\w/])(?:wiki|book|_loose-ends)/[\w./-]*")),
    ("issue or PR", re.compile(r"(?<![\w&])#\d+\b")),
    ("date", re.compile(r"\b20\d\d-\d\d-\d\d\b")),
)


def private_names(source):
    """The [move-skill] private list of the source repository."""
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=source,
                         capture_output=True, text=True)
    if top.returncode:
        sys.exit(f"refusing: {source} is not in a git working tree")
    found = [path for path in (Path(top.stdout.strip()) / name
                               for name in CONFIG_PATHS) if path.is_file()]
    if len(found) != 1:
        sys.exit(f"refusing: {source} needs exactly one of "
                 + " and ".join(CONFIG_PATHS))
    try:
        table = tomllib.loads(found[0].read_text()).get("move-skill", {})
    except ValueError as error:
        sys.exit(f"refusing: cannot read {found[0]}: {error}")
    names = table.get("private") if isinstance(table, dict) else None
    if not isinstance(names, list) or not names or not all(
            isinstance(name, str) and name.strip() for name in names):
        sys.exit(f"refusing: list the source repository's private names as "
                 f"`private` in [move-skill] in {found[0]}")
    return names


def is_public_address(text):
    """True for text that is no address, or an address anyone may print."""
    if ":" in text and len([group for group in text.split(":") if group]) < 3:
        return True  # `a::b` in code is far likelier than so short an address
    try:
        address = ipaddress.ip_address(text)
    except ValueError:
        return True
    return (address.is_loopback or address.is_unspecified
            or any(address in block for block in DOCUMENTATION
                   if block.version == address.version))


def private_in(line, names):
    """What is private in a line, one string each."""
    found = [f"listed name {match[0]}" for match in names.finditer(line)]
    if ALLOW in line:
        return found
    found += [f"email address {match[0]}" for match in EMAIL.finditer(line)
              if not EMAIL_ALLOWED.search(match[0].split("@")[1])
              and "noreply" not in match[0]
              and not match[0].startswith("git@")]
    found += [f"home directory {match[0]}" for match in HOME.finditer(line)
              if match[1].lower() not in HOME_ALLOWED]
    found += [f"address {match[0]}" for pattern in (IPV4, IPV6)
              for match in pattern.finditer(line)
              if not is_public_address(match[0])]
    found += [f"tailnet name {match[0]}" for match in TAILNET.finditer(line)]
    found += ["private key" for _ in PRIVATE_KEY.finditer(line)]
    return found


def local_in(line):
    if ALLOW in line:
        return []
    return [f"{kind} {match[0]}" for kind, pattern in LOCAL
            for match in pattern.finditer(line)]


def read_all(paths):
    """[(label, published name, text)] for every file the paths name. The
    published name leaves out the directories above the path that was given,
    which are this machine's."""
    texts = []
    for path in paths:
        if path == "-":
            texts.append(("standard input", "", sys.stdin.read()))
            continue
        path = Path(path)
        if path.is_dir():
            files = sorted(file for file in path.rglob("*") if file.is_file()
                           and "__pycache__" not in file.parts
                           and ".git" not in file.parts)
            if not files:
                sys.exit(f"refusing: {path} holds no files")
        elif path.is_file():
            files = [path]
        else:
            sys.exit(f"refusing: no {path}")
        above = path.resolve().parent
        texts += [(str(file), str(file.resolve().relative_to(above)),
                   file.read_text(errors="replace")) for file in files]
    return texts


def main(argv=None):
    parser = argparse.ArgumentParser(prog="scrub.py",
                                     description=__doc__.split("\n")[0])
    parser.add_argument("--source", required=True, metavar="REPO",
                        help="the repository the text comes from")
    parser.add_argument("paths", nargs="+", metavar="path")
    args = parser.parse_args(argv)
    # A git hook exports these, and they would redirect every git call.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                 "GIT_COMMON_DIR", "GIT_PREFIX"):
        os.environ.pop(name, None)
    listed = private_names(args.source)
    names = re.compile(r"(?<![A-Za-z0-9])(?:"
                       + "|".join(re.escape(name) for name in listed)
                       + r")(?![A-Za-z0-9])", re.I)
    private = local = 0
    texts = read_all(args.paths)
    for label, published, text in texts:
        for match in names.finditer(published):
            print(f"PRIVATE {label}: listed name {match[0]} in the path")
            private += 1
        for number, line in enumerate(text.splitlines(), 1):
            for what in private_in(line, names):
                print(f"PRIVATE {label}:{number}: {what}")
                private += 1
            for what in local_in(line):
                print(f"LOCAL   {label}:{number}: {what}")
                local += 1
    print(f"{len(texts)} file(s), {len(listed)} listed name(s): "
          f"{private} private, {local} to read")
    return 1 if private else 0


if __name__ == "__main__":
    sys.exit(main())
