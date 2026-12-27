"""Which docs an audit covers, and which paths of the repository a doc cites.
Imported by doc_drift.py and doc_partition.py. Read-only.

Settings come from the [docs-audit-all] table of `.helen/config.toml` or
`.agents/.helen/config.toml` in the repository. All are optional:

  docs   which docs there are, as git glob pathspecs: `*` stays in one directory, and
         `**` does not. Default: the Markdown files at the top, in `docs/`, `doc/` and
         `wiki/`, rules and skills in `.agents/`, and helen's extensions. git does not
         follow a link to a directory, so a skill that is a link to a shared copy is
         left out
  areas  names of topics. A rule file goes with the docs of the first name that is in
         one of its `paths:`; default: none
"""
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

CONFIG_PATHS = (".helen/config.toml", ".agents/.helen/config.toml")
DEFAULTS = {"docs": ["*.md", "docs/**/*.md", "doc/**/*.md", "wiki/**/*.md",
                     ".agents/rules/*.md", ".agents/skills/*/SKILL.md",
                     ".helen/skills/extensions/*.md",
                     ".agents/.helen/skills/extensions/*.md"],
            "areas": []}
BACKTICK = re.compile(r"`([^`\n]+)`")
MDLINK = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")
DATE = re.compile(r"^_Last modified:\s*(\d{4}-\d{2}-\d{2})_", re.M)
# A name without a directory counts as a path only with one of these.
EXTS = (".nix", ".py", ".sh", ".md", ".yaml", ".yml", ".json", ".toml",
        ".just", ".justfile", ".bash", ".c", ".cc", ".cfg", ".conf", ".cpp",
        ".css", ".go", ".h", ".html", ".ini", ".java", ".js", ".jsx", ".kt",
        ".lua", ".php", ".pl", ".rb", ".rs", ".sql", ".swift", ".tf", ".ts",
        ".tsx", ".zig", ".zsh")
MAX_AMBIGUOUS = 1  # a short name matching more tracked paths than this is skipped


def top_of(directory):
    """The top of the checkout that holds a directory."""
    # A git hook exports these, and they would redirect every git call.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                 "GIT_COMMON_DIR", "GIT_PREFIX"):
        os.environ.pop(name, None)
    top = git(directory, "rev-parse", "--show-toplevel").rstrip("\n")
    if not top:
        sys.exit(f"refusing: {directory} is not in a git working tree")
    return Path(top)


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


def read_settings(top):
    return read_table(top, "docs-audit-all", DEFAULTS)


def normalize(token):
    """The path without `.` and `..`, so that a link from a nested page still
    ends like the path that it means."""
    return "/".join(part for part in token.split("/")
                    if part not in (".", ".."))


def git(root, *args):
    completed = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                               text=True)
    return completed.stdout if completed.returncode == 0 else ""


def docs(root):
    """Sorted paths of every doc in scope, new files that git does not ignore
    included. A page that is a link to another one is a path of its own."""
    listed = git(root, "ls-files", "-z", "--cached", "--others",
                 "--exclude-standard", "--deduplicate", "--",
                 *(f":(top,glob){pattern}"
                   for pattern in read_settings(root)["docs"]))
    return sorted(path for path in listed.split("\0")
                  if path and (Path(root) / path).exists())


class Index:
    """Tracked files and directories, for resolving a cited token."""

    def __init__(self, root):
        self.files = set(filter(None, git(root, "ls-files", "-z").split("\0")))
        self.dirs = {"/".join(file_name.split("/")[:depth]) for file_name in self.files
                     for depth in range(1, file_name.count("/") + 1)}
        self.all = self.files | self.dirs
        self.by_name = {}
        for path in self.all:
            parts = path.split("/")
            for depth in range(len(parts)):
                self.by_name.setdefault("/".join(parts[depth:]), []).append(path)

    def resolve(self, token):
        """The path that a cited word stands for, or None when it is not known, when it
        fits several paths, or when it is a plain word."""
        target = normalize(token.strip().rstrip("/"))
        target = re.sub(r":\d+(-\d+)?$", "", target)
        if not target or target.startswith(("http", "~")) \
                or any(char in target for char in " *<>{}$|()="):
            return None
        if "/" not in target and not target.endswith(EXTS):
            return None
        if target in self.all:
            return target
        hits = self.by_name.get(target, [])
        return hits[0] if len(hits) <= MAX_AMBIGUOUS and hits else None


def cited(text, index):
    """The tracked files and directories that a text cites."""
    paths = {index.resolve(match.group(1)) for pattern in (BACKTICK, MDLINK)
             for match in pattern.finditer(text)}
    return paths - {None}


def last_modified(root, rel):
    """(date, source): the `_Last modified:_` line, else last commit date."""
    text = (Path(root) / rel).read_text(errors="replace")
    match = DATE.search(text)
    if match:
        return match.group(1), "line"
    commit_date = git(root, "log", "-1", "--no-show-signature", "--format=%cs", "--",
                      rel).strip()
    return (commit_date or None), "git"
