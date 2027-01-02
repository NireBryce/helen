#!/usr/bin/env python3
"""List helen's skills, copy chosen ones into a repository, and check the
copies. Do the same for GitHub Actions workflows, the templates of pull
requests and issues, the hooks and rules of Claude Code, and check scripts. Compile an
AGENTS.md from shared and local portals.

  helen.py list
  helen.py add <skill> [--repo DIR] [--update] [--from DIR]
  helen.py sync  [--repo DIR] [--update] [--from DIR] [--force] [--all]
  helen.py check [--repo DIR]...
  helen.py actions list
  helen.py actions compare [--repo DIR] [--update] [--from DIR]
  helen.py actions sync    [--repo DIR] [--update] [--from DIR] [--force]
                           [--seen KEY]
  helen.py actions check   [--repo DIR]
  helen.py templates list | compare | sync | check     with the same options
  helen.py hooks     list | compare | sync | check
  helen.py rules     list | compare | sync | check
  helen.py checks    list | compare | sync | check
  helen.py portals    list | compare | sync | check
  helen.py portals decide <portal or rule> <choice> [--repo DIR]

`compare` and `check` take --repo more than once, for several repositories.

`list` prints each skill of the helen checkout this file is in: its name,
the path of its SKILL.md, and its description.

`add`, `sync` and `check` act on a repository's config folder, `.helen/` or
`.agents/.helen/` at its top (having both is an error):

  config.toml             written by hand; see below
  lock.json               written by sync: the helen commit, file hashes
  helen.py                written by sync: a copy of this file, so the
                          repository can run `check` with no helen checkout
  skills/remote/<name>/   written by sync: exact copies of helen's skills
  skills/extensions/<name>.md   this repository's additions to a shared skill
  skills/local/<name>/    skills only this repository has
  skills/compiled/<name>/ written by portals sync: a shared skill with its extension

config.toml:

  skills = ["use-a-worktree"]                      # required
  source = "https://github.com/NireBryce/helen"   # optional, this default
  ref = "main"                                     # optional, this default

`sync` copies the listed skills from the commit in lock.json. With no lock
file, or with --update, it takes the commit `ref` names and records it. It
then links every remote and local skill into `.agents/skills/`, and creates
the `.claude/skills` link to that directory when the path is free. When it is
not, sync changes nothing there, and names the skills that Claude Code does not
see. --from copies from a local helen checkout instead, uncommitted edits
included; `check` fails on a copy of uncommitted edits, so that nobody commits
one by mistake. sync refuses to overwrite a remote copy that was edited, unless --force.

A shared skill ends with its version and its date, and VERSION below is that of helen as a
whole. sync records VERSION in the lock file. It refuses to replace a skill, or helen
itself, with an older version, unless --force, and prints each version that changed.

With --all, `sync` also runs `actions sync`, `templates sync` and so on, for each of
those tables that config.toml has, with the same --update and --force. It passes --from on
only to a table whose `source` is "helen". It uses the copy of this file that it has just
written, which can know more tables than the one that was started. A table that refuses
does not stop the others: sync names it at the end, and the exit status is 1.

`add` puts one more skill in the `skills` list of config.toml, removes the
repository's own skill of that name, and syncs. That skill is
`.agents/skills/<name>`, or `skills/local/<name>` in the config folder. It
refuses when that skill can be newer than helen's: when its date, or the day of the last
commit that changed it, is not before the date of helen's skill. --force replaces it. It
removes only what git can give back: it refuses when a file there is changed,
untracked or ignored. When it refuses, it has changed nothing. Without --update
it takes the skill from the commit in lock.json, so that no other skill
changes. Scripts and tests that the old skill kept elsewhere stay.

`check` changes nothing and uses no network. It fails when a file differs
from the lock, a listed skill is missing, a link is missing or wrong, an
extension names a skill that is not listed, or `.claude/skills` exists and a
skill cannot be reached through it. With an [actions], [templates],
[hooks], [rules], [checks] or [portals] table in config.toml it checks those too.

`actions` keeps workflows in `.github/workflows/`, by a table in config.toml:

  [actions]
  source = "helen"         # optional: where they come from; see below
  ref = "main"             # optional: the branch or tag of another repository
  trusted = []             # optional: repositories of other owners to accept
  pins = true              # optional: also set the versions of the actions that
                           # the repository's own workflows use
  workflows = ["update-flake-lock"]

  [actions.update-flake-lock]   # the settings of one; `actions list` has them
  base = "main"

`source` is one of these:
  "helen"        the workflows and versions in helen's `managed-files/actions/`
  "owner/name"   another repository on GitHub. Its workflows are copied as they
                 are, and its versions are the ones that they use. Another owner
                 than this repository's has to be in `trusted`, because a workflow
                 can read the secrets of the repository
  "here"         for helen itself, or a fork: the files in `managed-files/` of the
                 same repository. `check` fails when one changed after the sync
  "path.toml"    a file in this repository: `[workflows]` has a path for each
                 name, from the directory of the file, and `[pins."owner/name"]`
                 has a `commit` and a `version`

`actions sync` writes them, sets the versions, and records the commit of the
source and a hash of each file in actions-lock.json. Without --update it stays on
that commit. It refuses to write over an edited file, unless --force. A workflow
that is not listed any more is removed. It never changes a setting or a secret on
GitHub: it prints what is left to do there.

`actions compare` changes nothing. It is for a repository that has workflows
already. For a workflow that sync would replace, it prints what only the old one
does and what only the new one does: when it starts, its permissions, secrets,
jobs, the inputs of each action, messages, and commands. It names the places in
the repository that describe the old one, and each action whose version would
change. It reads the text of a workflow and does not run it, so read the old one
too. Then it prints a key. sync changes a file that it did not write only with
that key, --seen KEY, and only when git holds the workflow that it replaces. For a
file that sync wrote before, compare prints the whole change, and no key is needed.

`templates` works in the same way, with these differences:

  [templates]
  files = ["pull-request", "bug-report", "issue-config"]

  [templates.bug-report]        # `templates list` has the settings
  description = "It is broken."

It has no `pins`, and a written file has a [files] table. A file says where it goes
with a line `#: path: `. From another repository, the names are those of the files in
`.github/ISSUE_TEMPLATE/`, with `issue-config` for config.yml, and `pull-request`.
`compare` prints the sections, notes and fields that differ, and the whole change.
The forms that are not listed stay as they are.

`hooks` writes the scripts into `.agents/hooks/`, and adds what runs them to
`.claude/settings.json`, or to the file that it links to:

  [hooks]
  scripts = ["git-guard"]

  [hooks.git-guard]             # `hooks list` has the settings
  trunks = "main"

A script says when it runs with a line `#: on: <event> [<tools>] [<seconds>]`. sync adds
an entry only where none runs the script yet, and changes nothing else in the
settings. It takes the entry out again with the script. `check` fails when a hook does
not run any more, or when these settings turn all hooks off, because a guard that is off
looks the same as one that has nothing to say. It does not read a person's own settings.
From another repository, a name is that of the file, and the entries are those of its
settings.

`rules` writes files with `paths:` into `.claude/rules/helen/`, beside the rules of the
repository and never over them:

  [rules]
  topics = ["nix", "scripts"]

`checks` writes scripts into `.agents/checks/`, for the repository's CI, git hooks or
recipes to run. sync runs none of them, and does not change what does:

  [checks]
  names = ["no-faces"]

  [checks.short-names]          # `checks list` has the settings
  exclude = ["vendor/"]

`checks sync` names each file elsewhere in the repository that has the name of one of these
checks, because such a file is often an older copy.

`portals` compiles AGENTS.md, from portals of helen and portals of the repository:

  [portals]
  agents = ["about", "write-plainly"]      # in the order of the file

  [portals.write-plainly]       # `portals list` has the settings and the rules
  drop = ["variables"]          # rules to leave out
  after = { dates = ["zones"] } # local portals to put behind a rule

`portals/base/` has helen's text of each rule that the repository replaces or drops, as it was
at the last sync without a finding. A local portal that still says that text is removed when
helen changes it. One that has that text with whole paragraphs before or after it gets helen's
new text in its place, and keeps the paragraphs.

A portal of the repository is `portals/local/<name>.md` in the config folder. With the name of
a shared portal, or `<portal>.<rule>.md`, it replaces that text. sync copies the shared ones to
`portals/shared/`. In an AGENTS.md that helen did not write, it takes the text between markers
(`<!-- block:<name> -->` to `<!-- /block:<name> -->`) for the local portals, and needs the key
that compare prints. CLAUDE.md has to be a link to AGENTS.md, or not there.

`extensions = { <skill> = ["org.md", "<skill>.md"] }` in [portals] compiles several files of
skills/extensions/ into one skill, in that order.

`portals/skill-steps/<skill>/<number>.md` replaces that step of a compiled skill, and
[portals.skill-steps.<skill>] takes `drop` = [numbers] and `after` = { number = ["name"] },
where <name>.md is in the same folder. A step is an item of a numbered list.

`source = "owner/name"` in the table of a portal takes that portal from another repository,
at its `ref`, "main" without one. It has the file in `managed-files/portals/` or `portals/`.
An owner other than that of this repository has to be in `trusted`.

`skills` in [portals] lists skills to compile. sync then puts the extension of this repository
at the end of the skill, in `skills/compiled/<name>/`, and links that one. The copy in
`skills/remote/` stays as it is.

`source = "here"` in [portals] is for helen itself, or a fork: the shared portals are in
`managed-files/portals/` of the same repository, or in `portals/` when it does not have that
folder. sync copies none of them, and the lock file has no commit.

When the two texts of a rule differ, sync takes helen's only if git says that it changed on a
later day. Otherwise it keeps the text of the repository and prints a finding, also when helen
changes a rule that the repository replaces or drops. `check` prints the open findings and does
not fail because of them. `portals decide` settles one, until one of the two texts changes:
`take-helen` and `setting` delete the local file, `to-helen` and `local` keep it.

`actions check` changes nothing and uses no network. It fails when a file differs
from the lock, or [actions] changed since the last sync. With `pins` it reads every
workflow of the repository too, and fails when an action is not pinned to a commit, or
is not at the version in the lock.

Exit status: 0; 1 on a refusal or a failed check; 2 on usage.
Python 3.11+, standard library only.
"""
import argparse
import collections
import datetime
import difflib
import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

# The version of everything that helen shares, and its day. `scripts/stamp.py update`
# changes both, and CI fails when a shared file changed and they did not.
VERSION = "0.3.23"
VERSION_DATE = "2027-01-01"

CONFIG_DIRS = (".helen", ".agents/.helen")
DEFAULT_SOURCE = "https://github.com/NireBryce/helen"
SKILL_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
CACHE = "__pycache__"
# Set for each table by `sync --all`, which has printed the note about the commit already.
NOTED = "HELEN_NOTED"


def git(*args, cwd=None):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                            text=True)
    if result.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{result.stderr.strip()}")
    return result.stdout.strip()


# ---- a helen checkout -------------------------------------------------

def frontmatter(skill_file):
    """The `key: value` lines of a SKILL.md's frontmatter."""
    lines = skill_file.read_text().splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return {}
    fields = {}
    for line in lines[1:lines.index("---", 1)]:
        key, colon, value = line.partition(": ")
        if colon:
            fields[key] = value.strip()
    return fields


STAMP = re.compile(r"^_Version: (\d+)_\n_Last modified: (\d{4}-\d\d-\d\d)_\s*\Z", re.M)
DAY = re.compile(r"^_Last modified: (\d{4}-\d\d-\d\d)_\s*\Z", re.M)


def stamp_of(directory):
    """(version, day) from the end of a SKILL.md. The version is 0 when it has none, and
    the day is ""."""
    skill_file = directory / "SKILL.md"
    if not skill_file.is_file():
        return 0, ""
    text = skill_file.read_text(errors="replace")
    stamp, day = STAMP.search(text), DAY.search(text)
    return (int(stamp[1]) if stamp else 0), (day[1] if day else "")


def last_day(directory):
    """The day on which a skill changed last: the later one of the date in it and the day
    of the last commit that changed its folder. "" when neither is there."""
    committed = subprocess.run(
        ["git", "log", "-1", "--date=format-local:%Y-%m-%d", "--format=%cd", "--",
         directory.name], cwd=directory.parent, capture_output=True, text=True)
    return max(stamp_of(directory)[1], committed.stdout.strip())


def version_in(tool):
    """The VERSION in a copy of this file, without running it. "" when it has none."""
    found = tool.is_file() and re.search(r'^VERSION = "([\d.]+)"$', tool.read_text(), re.M)
    return found[1] if found else ""


def numbers(version):
    """A version that can be compared: 0.10.0 comes after 0.9.0."""
    return [int(part) for part in version.split(".") if part]


def shared_skills(checkout):
    """{skill name: directory} over every plugin of a helen checkout. A plugin holds a link
    to each of its skills, and the directory returned is the one that the link leads to,
    because git dates the files there and not the link."""
    found = {}
    for skill_file in sorted(checkout.glob("plugins/*/skills/*/SKILL.md")):
        name = skill_file.parent.name
        if name in found:
            sys.exit(f"two plugins hold a skill named {name}")
        found[name] = skill_file.parent.resolve()
    return found


def own_checkout():
    """The helen checkout that this file is in. The copy in another repository is in
    none, and has nothing to list."""
    checkout = Path(__file__).resolve().parent.parent
    if not shared_skills(checkout):
        sys.exit("this file is not in a helen checkout, so it has nothing to list; "
                 "run `list` from one")
    return checkout


def cmd_list(_args):
    for name, directory in shared_skills(own_checkout()).items():
        skill_file = directory / "SKILL.md"
        print(f"{name}\n  {skill_file}\n  "
              f"{frontmatter(skill_file).get('description', '')}")
    return 0


# ---- a repository's config folder --------------------------------------

class Target:
    """One repository: its config folder, settings and lock."""

    def __init__(self, repo):
        self.top = Path(git("rev-parse", "--show-toplevel", cwd=repo))
        found = [self.top / name for name in CONFIG_DIRS
                 if (self.top / name / "config.toml").is_file()]
        if len(found) != 1:
            sys.exit(f"{self.top} needs exactly one of "
                     + " and ".join(f"{name}/config.toml"
                                    for name in CONFIG_DIRS)
                     + f"; it has {len(found)}")
        self.folder = found[0]
        self.remote = self.folder / "skills" / "remote"
        self.compiled = self.folder / "skills" / "compiled"
        self.local = self.folder / "skills" / "local"
        self.lock_file = self.folder / "lock.json"
        self.read_config()
        self.lock = read_lock(self.lock_file)

    def read_config(self):
        path = self.folder / "config.toml"
        try:
            config = tomllib.loads(path.read_text())
        except ValueError as error:
            sys.exit(f"cannot read {path}: {error}")
        self.skills = config.get("skills")
        self.source = config.get("source", DEFAULT_SOURCE)
        self.ref = config.get("ref", "main")
        if not isinstance(self.skills, list) or not all(
                isinstance(name, str) and SKILL_NAME.fullmatch(name)
                for name in self.skills):
            sys.exit(f"{path}: `skills` must be a list of skill names")
        # ManagedPortals checks this list, and writes the compiled skills.
        portals = config.get("portals")
        listed = portals.get("skills") if isinstance(portals, dict) else None
        self.compiled_skills = listed if isinstance(listed, list) else []
        layers = portals.get("extensions") if isinstance(portals, dict) else None
        self.layers = {file for files in layers.values() if isinstance(files, list)
                       for file in files if isinstance(file, str)} \
            if isinstance(layers, dict) else set()
        for key in ("source", "ref"):
            value = getattr(self, key)
            if not isinstance(value, str) or value.startswith("-"):
                sys.exit(f"{path}: `{key}` is not usable: {value!r}")

    def local_skills(self):
        return sorted(path.parent.name
                      for path in self.local.glob("*/SKILL.md"))

    def written_files(self):
        """The files sync owns, as {path relative to the folder: hash}."""
        paths = [path for path in self.remote.rglob("*")
                 if (path.is_file() or path.is_symlink())
                 and CACHE not in path.parts]
        tool = self.folder / "helen.py"
        if tool.is_file():
            paths.append(tool)
        return {str(path.relative_to(self.folder)): digest(path)
                for path in sorted(paths)}

    def edited(self):
        """How the files sync owns differ from the lock, one line each."""
        locked, present = self.lock.get("files", {}), self.written_files()
        rows = []
        for name in sorted(set(locked) | set(present)):
            if name not in present:
                rows.append(f"missing: {name}")
            elif name not in locked:
                rows.append(f"not from helen: {name}")
            elif locked[name] != present[name]:
                rows.append(f"edited: {name}")
        return rows

    def links(self):
        """{link path: skill directory it must point at}."""
        directory = self.top / ".agents" / "skills"
        # Before the first `portals sync`, a skill to compile is only in `remote`.
        wanted = {name: self.compiled / name
                  if name in self.compiled_skills
                  and (self.compiled / name / "SKILL.md").is_file()
                  else self.remote / name for name in self.skills}
        wanted.update((name, self.local / name)
                      for name in self.local_skills())
        return {directory / name: path for name, path in wanted.items()}

    def unseen(self):
        """What to tell the user when `.claude/skills` is there and does not lead
        to every skill; "" otherwise. Claude Code reads only that directory."""
        claude = self.top / ".claude" / "skills"
        if not claude.is_symlink() and not claude.exists():
            return ""
        names = [link.name for link, skill in self.links().items()
                 if os.path.realpath(claude / link.name)
                 != os.path.realpath(skill)]
        if not names:
            return ""
        return ("Claude Code does not see " + ", ".join(names)
                + ": .claude/skills is not a link to .agents/skills. Move the "
                "skills that only this repository has to "
                + str(self.local.relative_to(self.top))
                + ", delete .claude/skills, and run sync; or link each skill there")

    def name_clashes(self):
        return sorted(set(self.skills) & set(self.local_skills()))


def read_lock(path):
    """What sync recorded in a lock file, or {} when there is none."""
    if not path.is_file():
        return {}
    try:
        lock = json.loads(path.read_text())
    except ValueError as error:
        sys.exit(f"cannot read {path}: {error}")
    if not isinstance(lock, dict) or not all(
            isinstance(lock.get(key, {}), dict) for key in ("files", "pins", "runs")):
        sys.exit(f"cannot read {path}: it is not a lock file. Restore it with git")
    return lock


def digest(path):
    if path.is_symlink():
        return "symlink:" + os.readlink(path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def points_at(link, directory):
    return link.is_symlink() and (Path(os.path.realpath(link))
                                  == Path(os.path.realpath(directory)))


# ---- sync --------------------------------------------------------------

def fetch(target, update, scratch):
    """Check out the wanted helen commit under scratch -> (path, commit)."""
    return clone(target.source, target.ref,
                 None if update else target.lock.get("commit"), scratch)


def clone(source, wanted, commit, scratch):
    """Check out a commit of a repository under scratch, or the one that
    `wanted` names when there is none -> (path, commit)."""
    checkout = Path(scratch) / "source"
    git("clone", "-q", "--no-checkout", "--", source, str(checkout))
    if not commit:
        for ref in (f"origin/{wanted}", wanted):
            result = subprocess.run(
                ["git", "rev-parse", "-q", "--verify", f"{ref}^{{commit}}"],
                cwd=checkout, capture_output=True, text=True)
            if result.returncode == 0:
                commit = result.stdout.strip()
                break
        else:
            sys.exit(f"{source} has no ref {wanted!r}")
    git("checkout", "-q", "--detach", commit, cwd=checkout)
    return checkout, commit


def local_source(path):
    """A local helen checkout -> (path, commit, or None when it is dirty)."""
    checkout = Path(git("rev-parse", "--show-toplevel", cwd=path))
    if git("status", "--porcelain", cwd=checkout):
        return checkout, None
    commit = git("rev-parse", "HEAD", cwd=checkout)
    if NOTED not in os.environ and git("remote", cwd=checkout) and not git(
            "for-each-ref", "--contains", commit, "refs/remotes", cwd=checkout):
        print(f"note: {commit[:12]} is in no remote branch that {checkout} knows. Push it "
              "before you commit the copies, or the next sync fails for everybody else")
    return checkout, commit


def check_links_free(target, replaced, names=None):
    """Refuse before writing anything when a link's path is taken, unless it is
    one of the paths that are about to be removed. `names` are the skills to look at,
    without it all of them."""
    directory = target.top / ".agents" / "skills"
    if not Path(os.path.realpath(directory)).is_relative_to(
            os.path.realpath(target.top)):
        sys.exit(f"{directory} points outside the repository")
    ours = Path(os.path.realpath(target.folder / "skills"))
    taken = [str(link) for link in target.links() if (names is None or link.name in names)
             and (link.is_symlink() or link.exists())
             and Path(os.path.realpath(link.parent)) / link.name not in replaced
             and not Path(os.path.realpath(link)).is_relative_to(ours)]
    if taken:
        sys.exit("already there and not made by sync:\n  " + "\n  ".join(taken)
                 + "\nMove a skill only this repository has to "
                 + f"{target.local}, or delete a copy the shared skill "
                 "replaces, after moving what is specific to this repository "
                 f"to {target.folder}/skills/extensions/")


def link_skill(target, link, skill):
    if points_at(link, skill):
        return
    if link.is_symlink():
        link.unlink()
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(os.path.relpath(os.path.realpath(skill), os.path.realpath(link.parent)))
    print(f"linked {link.relative_to(target.top)}")


def write_links(target):
    directory = target.top / ".agents" / "skills"
    directory.mkdir(parents=True, exist_ok=True)
    ours = Path(os.path.realpath(target.folder / "skills"))
    wanted = target.links()
    for entry in directory.iterdir():
        if (entry.is_symlink() and entry not in wanted
                and Path(os.path.realpath(entry)).is_relative_to(ours)):
            entry.unlink()
            print(f"unlinked {entry.relative_to(target.top)}")
    for link, skill in wanted.items():
        link_skill(target, link, skill)
    claude = target.top / ".claude" / "skills"
    if not claude.exists() and not claude.is_symlink():
        claude.parent.mkdir(exist_ok=True)
        claude.symlink_to("../.agents/skills")
        print("linked .claude/skills")


def shares_only(target):
    """The kinds of files that the repository takes from itself, when it takes nothing else, as
    helen does."""
    tables = read_toml(target.folder / "config.toml", "config.toml")
    kinds = {name: tables[name] for name in KINDS if name in tables}
    # With a lock file, `sync` still has to remove what it copied before.
    if target.skills or target.lock or not all(
            isinstance(table, dict) and table.get("source") == HERE for table in kinds.values()):
        return []
    return list(kinds)


def cmd_sync(args):
    target = Target(args.repo)
    own = shares_only(target)
    if own:
        sys.exit("this repository takes files only from itself, so there is nothing to copy. "
                 "Run " + " and ".join(f"{name} sync" for name in own))
    status = sync(target, args)
    return sync_kinds(target, args) if args.all and not status else status


def sync_kinds(target, args):
    """Run the sync of each kind that config.toml has a table for, with the helen.py that
    was just written."""
    tool, options = target.folder / "helen.py", ["--repo", str(target.top)]
    options += [word for word, given in (("--update", args.update), ("--force", args.force))
                if given]
    kinds = getattr(load_tool(tool), "KINDS", None)
    if kinds is None:
        sys.exit("this commit of helen has no other kinds of files; --update takes a "
                 "newer one")
    tables = read_toml(target.folder / "config.toml", "config.toml")
    refused = []
    for name in kinds:
        if name not in tables:
            continue
        print(f"== {name}", flush=True)
        command = [sys.executable, "-B", str(tool), name, "sync", *options]
        # The checkout is one of helen, and a table can have another source.
        if args.source_dir and isinstance(tables[name], dict) \
                and tables[name].get("source", "helen") == "helen":
            command += ["--from", args.source_dir]
        done = subprocess.run(command, stderr=subprocess.STDOUT,
                              env={**os.environ, NOTED: "1"})
        if done.returncode:
            refused.append(name)
    if refused:
        print("not synced: " + ", ".join(refused) + ". The reason is above")
    return 1 if refused else 0


def load_tool(path):
    """Another copy of this file, as a module, without leaving a compiled one."""
    specification = importlib.util.spec_from_file_location("other_helen", path)
    module = importlib.util.module_from_spec(specification)
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        specification.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


def wanted_skills(target, checkout, locked_commit):
    """{skill name: directory in helen} for each skill in the list, or a refusal.
    `locked_commit` is the commit in lock.json, when it is the one that is used."""
    available = shared_skills(checkout)
    missing = [name for name in target.skills if name not in available]
    if missing:
        hint = (f" at {locked_commit[:12]}, the commit in lock.json. --update takes the "
                "newest commit, for every skill" if locked_commit else "")
        sys.exit("helen has no skill named " + ", ".join(missing) + hint)
    for name in target.skills:
        for path in available[name].rglob("*"):
            if path.is_symlink():
                sys.exit(f"helen's {name} holds a symlink: {path.name}")
    return {name: available[name] for name in target.skills}


def older_than_here(target, sources, checkout):
    """What sync would replace with an older version, one line each."""
    here, there = version_in(target.folder / "helen.py"), \
        version_in(checkout / "scripts" / "helen.py")
    rows = older_helen(here, there)
    for name, directory in sources.items():
        (version, day), (other, _) = map(stamp_of, (target.remote / name, directory))
        if other < version:
            rows.append(f"{name}: version {version} ({day}) is here, and helen has "
                        + (f"version {other}" if other else "no version"))
    return rows


def older_helen(here, there):
    """The line for an older version of helen as a whole, in a list, or an empty list."""
    if numbers(there) >= numbers(here):
        return []
    return [f"helen: version {here} is here, and the source has {there or 'no version'}"]


def newer_own_skills(target, sources, replaced):
    """The repository's own skills that `add` would remove and that are not older than
    helen's, one line each."""
    rows, top = [], Path(os.path.realpath(target.top))
    for path in replaced:
        # A link is removed, and what it leads to stays.
        if path.is_symlink():
            continue
        source = sources[path.name]
        day, shared = last_day(path), stamp_of(source)[1] or last_day(source)
        # With the same day, the repository's change can be the later one.
        if day and day >= shared:
            rows.append(f"{path.relative_to(top)} is from {day}, and helen's "
                        f"{path.name} is from {shared or 'an unknown day'}")
    return rows


def replace_copies(target, sources, checkout):
    """Write the skills and helen.py in place of the copies that are there."""
    if target.remote.exists():
        shutil.rmtree(target.remote)
    for name, directory in sources.items():
        shutil.copytree(directory, target.remote / name,
                        ignore=shutil.ignore_patterns(CACHE))
    shutil.copyfile(checkout / "scripts" / "helen.py", target.folder / "helen.py")


def compared(lock, at_locked_commit):
    """`updated` for a lock file: the day on which its files were last compared with the
    newest version. A sync at the commit of the lock file does not look for a newer one,
    so it keeps the day. The skill `repo-status` reads it."""
    if not at_locked_commit:
        return {"updated": datetime.datetime.now(datetime.timezone.utc).date().isoformat()}
    return {"updated": lock["updated"]} if "updated" in lock else {}


def sync(target, args, replaced=(), prepare=lambda: None):
    """Copy the skills in. `prepare` runs when nothing can be refused any more,
    and removes the paths in `replaced`."""
    local = Path(os.path.realpath(target.local))
    clashes = [name for name in target.name_clashes()
               if local / name not in replaced]
    if clashes:
        sys.exit("both shared and local: " + ", ".join(clashes))
    edits = target.edited()
    if edits and not args.force:
        sys.exit("refusing to overwrite:\n  " + "\n  ".join(edits)
                 + "\nMake the change in helen or in an extension, then "
                 "run sync with --force")
    check_links_free(target, replaced)
    with tempfile.TemporaryDirectory() as scratch:
        if args.source_dir:
            checkout, commit = local_source(args.source_dir)
        else:
            checkout, commit = fetch(target, args.update, scratch)
        at_locked_commit = not args.source_dir and not args.update \
            and target.lock.get("commit")
        sources = wanted_skills(target, checkout, commit if at_locked_commit else None)
        newer = [] if args.force else [*older_than_here(target, sources, checkout),
                                       *newer_own_skills(target, sources, replaced)]
        if newer:
            sys.exit("refusing to replace what can be newer:\n  " + "\n  ".join(newer)
                     + "\nCompare the two, and put what helen lacks in helen or in an "
                     "extension. Then use --force")
        prepare()
        before = {name: stamp_of(target.remote / name)[0] for name in sources}
        before["helen"] = version_in(target.folder / "helen.py")
        replace_copies(target, sources, checkout)
    version = version_in(target.folder / "helen.py")
    target.lock_file.write_text(json.dumps(
        {"commit": commit, **({"version": version} if version else {}),
         **compared(target.lock, at_locked_commit),
         "files": target.written_files()}, indent=2) + "\n")
    write_links(target)
    for name, old in before.items():
        new = version if name == "helen" else stamp_of(target.remote / name)[0]
        if old and new != old:
            print(f"{name}: version {old} -> {new}")
    print(f"synced {len(target.skills)} skill(s) from "
          + (f"helen {commit[:12]}" if commit else "uncommitted edits"))
    if target.unseen():
        print(f"left to do: {target.unseen()}")
    return 0


# ---- add ---------------------------------------------------------------

SKILLS_LIST = re.compile(r"^skills[ \t]*=[ \t]*\[([^\]]*)\]", re.M)
LIST_ITEM = re.compile(r"\"[^\"\n]*\"|'[^'\n]*'")
REST_OF_LINE = re.compile(r"(?P<comma>(?:[ \t]*,)?)(?P<comment>[ \t]*#[^\n]*)")


def gap_before(text, item):
    """What separates an item from the one in front of it: a space, or a new line with
    the same indentation when the item starts its line."""
    lead = text[text.rfind("\n", 0, item.start()) + 1:item.start()]
    return " " if lead.strip() else "\n" + lead


def with_skill(text, name):
    """The text of a config.toml with one more skill in its list, and every
    other character as it was. None when that cannot be done safely."""
    listed = SKILLS_LIST.search(text)
    if not listed:
        return None
    items = list(LIST_ITEM.finditer(text, listed.start(1), listed.end(1)))
    names = [item[0][1:-1] for item in items]
    later = [item for item in items if item[0][1:-1] > name]
    if not items:
        start = end = listed.start(1)
        added = f'"{name}"'
    elif later and names == sorted(names):
        start = end = later[0].start()
        added = f'"{name}",{gap_before(text, later[0])}'
        names.insert(names.index(later[0][0][1:-1]), name)
    else:
        gap, start, end = gap_before(text, items[-1]), items[-1].end(), items[-1].end()
        added = f',{gap}"{name}"'
        # A comment on the line of the last item belongs to that item.
        rest = REST_OF_LINE.match(text, end)
        if gap != " " and rest and rest["comment"]:
            end = rest.end()
            added = f',{rest["comment"]}{gap}"{name}"{rest["comma"]}'
        names.append(name)
    edited = text[:start] + added + text[end:]
    # The patterns above do not know all of TOML, so compare what it means.
    try:
        wanted = {**tomllib.loads(text), "skills": names or [name]}
        return edited if tomllib.loads(edited) == wanted else None
    except ValueError:
        return None


def old_skills(target, name):
    """The repository's own skills of this name: real paths, links not
    followed. A link that sync made is not one."""
    links = Path(os.path.realpath(target.top / ".agents" / "skills"))
    ours = Path(os.path.realpath(target.folder / "skills"))
    link, found = links / name, []
    if (link.is_symlink() or link.exists()) and not Path(
            os.path.realpath(link)).is_relative_to(ours):
        found.append(link)
    local = ours / "local" / name
    if local.is_symlink() or local.exists():
        found.append(local)
    return found


def not_in_git(path):
    """The files at a path that the last commit cannot give back."""
    rows = subprocess.run(
        ["git", "status", "--porcelain", "-z", "--no-renames", "--ignored",
         "--untracked-files=all", "--", path.name], cwd=path.parent,
        capture_output=True, text=True)
    if rows.returncode:
        sys.exit(f"cannot ask git about {path}: {rows.stderr.strip()}")
    return [row[3:] for row in rows.stdout.split("\0")
            if row and CACHE not in Path(row[3:]).parts]


def cmd_add(args):
    target, name = Target(args.repo), args.skill
    if (target.top / "scripts/helen.py").is_file() and (target.top / "plugins").is_dir():
        sys.exit("this is a checkout of helen, which has its skills in .agents/skills/ already")
    config = target.folder / "config.toml"
    if not SKILL_NAME.fullmatch(name):
        sys.exit(f"{name!r} is not the name of a skill")
    if name in target.skills:
        sys.exit(f"{config} lists one already: {name}. Run sync")
    edited = with_skill(config.read_text(), name)
    if edited is None:
        sys.exit(f"cannot edit `skills` in {config}; add {name} by hand, then "
                 "run sync")
    top = Path(os.path.realpath(target.top))
    replaced = old_skills(target, name)
    for path in replaced:
        if not path.is_relative_to(top):
            sys.exit(f"{path} is outside the repository")
        at_risk = not_in_git(path)
        if at_risk:
            sys.exit(f"refusing to remove {path.relative_to(top)}: the last "
                     "commit does not hold\n  " + "\n  ".join(at_risk))

    def prepare():
        config.write_text(edited)
        print(f"added {name} to {config.relative_to(target.top)}")
        for path in replaced:
            shown = path.relative_to(top)
            if path.is_symlink():
                kept = os.path.relpath(os.path.realpath(path), top)
                path.unlink()
                print(f"removed {shown}, a link; {kept} is still there")
                continue
            shutil.rmtree(path)
            print(f"removed {shown}; to read it, run git show "
                  f"HEAD:{shown}/SKILL.md")

    target.skills.append(name)
    sync(target, args, replaced, prepare)
    extension = target.folder / "skills" / "extensions" / f"{name}.md"
    if replaced and not extension.is_file():
        print("left to do: compare the old skill with the shared one, and put "
              "what is\ntrue only in this repository in "
              f"{extension.relative_to(target.top)}")
    if replaced:
        print(f"left to do: find what names the old files: git grep -n -e {name}")
    return 0


# ---- check -------------------------------------------------------------

def copy_problems(target):
    """What is wrong with the copies of the skills and with their extensions."""
    if not target.lock:
        return [] if shares_only(target) else ["no lock.json; run sync"]
    problems = target.edited()
    if not target.lock.get("commit"):
        problems.append("synced from uncommitted edits; land them in helen "
                        "and run sync --update")
    for name in target.name_clashes():
        problems.append(f"both shared and local: {name}")
    for name in target.skills:
        if not (target.remote / name / "SKILL.md").is_file():
            problems.append(f"listed but not synced: {name}")
    for path in target.remote.glob("*"):
        if path.name not in target.skills:
            problems.append(f"synced but not listed: {path.name}")
    for path in (target.folder / "skills" / "extensions").glob("*"):
        if path.name not in target.layers \
                and (path.suffix != ".md" or path.stem not in target.skills):
            problems.append(f"extension of no listed skill: {path.name}")
    return problems


def link_problems(target):
    """The skills that an agent cannot reach."""
    problems = [f"not linked: {link.relative_to(target.top)}"
                for link, skill in target.links().items() if not points_at(link, skill)]
    return problems + ([target.unseen()] if target.unseen() else [])


def kind_problems(target):
    """What is wrong with the other files, for each kind."""
    problems = []
    for kind in KINDS.values():
        managed = managed_for(target, kind)
        if managed.table is not None:
            problems += managed.problems()
        elif managed.lock.get("files"):
            problems.append(
                f"[{kind.name}] is gone from config.toml, and what it wrote is still "
                f"here: put it back with `{kind.listing} = []` and run {kind.name} "
                "sync, which removes it"
                + (", and leaves AGENTS.md as it is" if kind.name == "portals" else ""))
    return problems


def managed_for(target, kind):
    return (ManagedPortals if kind.name == "portals" else Managed)(target, kind)


def cmd_check(args):
    target = Target(args.repo)
    problems = copy_problems(target) + link_problems(target) + kind_problems(target)
    for problem in problems:
        print(problem)
    if not problems:
        print(f"ok: {len(target.skills)} shared, "
              f"{len(target.local_skills())} local")
    for row in managed_for(target, KINDS["portals"]).findings():
        print("\n" + row)
    return 1 if problems else 0


# ---- actions: where they come from -------------------------------------

WORKFLOWS = ".github/workflows"
CHECKS = ".agents/checks"


class Kind:
    """One kind of file that helen writes into a repository. `name` is its table
    in config.toml and its command, `listing` the key that lists what to write,
    and `word` what one is called. `find` gives the ones that another repository
    has: {name: path from its top}. Without it, the files come only from helen."""

    def __init__(self, name, listing, word, folder, place, find, **defaults):
        self.name, self.listing, self.word = name, listing, word
        self.folder, self.place, self.find = folder, place, find
        self.defaults = {**({"source": "helen", "ref": "main", "trusted": []}
                            if find else {}), listing: [], **defaults}


def names_of(paths, top):
    """{name: path}. A name has small letters and hyphens, as in config.toml."""
    return {re.sub(r"[_.]", "-", path.stem).lower(): str(path.relative_to(top))
            for path in paths}


def find_workflows(top):
    return {path.stem: str(path.relative_to(top)) for path in workflow_files(top)}


def find_templates(top):
    folder = top / ".github"
    found = names_of([path for path in sorted((folder / "ISSUE_TEMPLATE").glob("*"))
                      if path.is_file()], top)
    if "config" in found:
        found["issue-config"] = found.pop("config")
    for path in pull_request_templates(top)[:1]:
        found["pull-request"] = str(path.relative_to(top))
    return found


def pull_request_templates(top):
    """Every file that GitHub could take as the template for a pull request, the
    one that it takes first. It ignores the case of the letters."""
    return [path for folder in (top / ".github", top, top / "docs")
            if folder.is_dir() for path in sorted(folder.iterdir())
            if path.name.lower() == "pull_request_template.md" and path.is_file()]


def find_hooks(top):
    return names_of([path for place in (".agents/hooks", ".claude/hooks")
                     for path in sorted((top / place).glob("*")) if path.is_file()],
                    top)


def find_rules(top):
    return names_of([path for place in (".agents/rules", ".claude/rules")
                     for path in sorted((top / place).glob("*.md"))], top)


def find_checks(top):
    return names_of(sorted((top / CHECKS).glob("*.py")), top)


# The folder in helen that has the folders of all kinds.
MANAGED = "managed-files"
KINDS = {kind.name: kind for kind in (
    Kind("actions", "workflows", "workflow", "actions/workflows",
         WORKFLOWS + "/{name}.yml", find_workflows, pins=True),
    Kind("templates", "files", "template", "templates", None, find_templates),
    Kind("hooks", "scripts", "hook", "hooks", ".agents/hooks/{name}", find_hooks),
    # In a folder of their own, so that they never replace a repository's rule.
    Kind("rules", "topics", "rule", "rules", ".claude/rules/helen/{name}.md",
         find_rules),
    Kind("checks", "names", "check", "checks", CHECKS + "/{name}.py", find_checks),
    # Compiled into one file, by ManagedPortals and PortalPlan.
    Kind("portals", "agents", "portal", "portals", "{name}.md", None, source="helen",
         skills=[], extensions={}, trusted=[], **{"skill-steps": {}}))}
SETTINGS = ".claude/settings.json"
RULE_FOLDERS = (".agents/rules", ".claude/rules")
REPOSITORY = re.compile(r"[A-Za-z0-9][\w.-]*/[\w.-]+")
COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
# A file below a folder such as `.agents` in a command, from that folder on. The path can
# be relative, and can have such a folder more than once.
NAMED_FILE = re.compile(r"(?<![\w.-])(?=(\.[\w-]+/[\w./-]+))")
RUNS = re.compile(r"^#: on: (\w+)(?: ([A-Za-z_][\w|.*]*))?(?: (\d+))?$", re.M)
# `uses:` with an action on GitHub. One that starts with `./` or `docker://` is
# not one, and neither is a line that is a comment.
USES = re.compile(r"^(?P<start>[ \t]*(?:-[ \t]+)?uses:[ \t]*)(?P<quote>[\"']?)"
                  r"(?P<name>[A-Za-z0-9][\w.-]*/[\w.-]+)(?P<below>(?:/[^\s@\"']+)?)"
                  r"@(?P<ref>[^\s\"'#]+)(?P=quote)[ \t]*(?:#[ \t]*(?P<note>.*))?$",
                  re.M)
OWN_FILE = re.compile(r"^[ \t]*(?:-[ \t]+)?uses:[ \t]*[\"']?\./", re.M)
PLACEHOLDER = re.compile(r"@([a-z][a-z-]*)@")
# A line of YAML whose whole value is one setting, which is then written as JSON.
WHOLE_VALUE = re.compile(r"([ \t]*(?:- )?[\w-]+: )@([a-z][a-z-]*)@")
# A value goes into YAML and into shell text, so it has none of their signs.
USABLE = re.compile(r"[A-Za-z0-9 .:/,*_+-]*")


class Setup:
    """What a source holds: the text of each file, where each one goes, and the
    versions of actions. `filled` is whether the files take settings. `bundles` has
    the files of each name, because a hook can have several. `runs` has when Claude
    Code runs a file: [(event, tools or "", seconds or 0)]. `version` is that of helen,
    and "" for another source. `here` is whether the source is the repository itself."""
    version, here = "", False

    def __init__(self, origin, pins, texts, places, filled, bundles=None, runs=None):
        self.origin, self.pins, self.texts = origin, pins, texts
        self.places, self.filled = places, filled
        self.bundles = bundles or {name: [name] for name in texts}
        self.runs = runs if runs is not None else {
            name: [(match[1], match[2] or "", int(match[3] or 0))
                   for match in RUNS.finditer(text)] for name, text in texts.items()}


def read_pins(table, where):
    """{action: (commit, version)}"""
    pins = {}
    for name, pin in table.items():
        if not REPOSITORY.fullmatch(name) or not isinstance(pin, dict) \
                or set(pin) != {"commit", "version"} \
                or not all(isinstance(value, str) for value in pin.values()) \
                or not COMMIT.fullmatch(pin["commit"]) \
                or not USABLE.fullmatch(pin["version"]):
            sys.exit(f"{where}: the pin of {name!r} needs a full commit and a "
                     "version")
        pins[name] = (pin["commit"], pin["version"])
    return pins


def read_toml(path, shown):
    try:
        return tomllib.loads(path.read_text())
    except (OSError, ValueError) as error:
        sys.exit(f"cannot read {shown}: {error}")


def place_of(kind, name, text, origin):
    """Where a file goes: what its `#: path: ` line says, or the kind's place."""
    match = re.search(r"^#: path: (.+)$", text, re.M)
    place = match[1].strip() if match else (kind.place or "").format(
        name=Path(name).name)
    if not place or Path(place).is_absolute() or ".." in Path(place).parts:
        sys.exit(f"{origin}: {name} does not say where it goes, with `#: path: ` "
                 "and a path in the repository")
    return place


def shared_folder(checkout, folder):
    """The path of a folder with shared files, from the top of a checkout of helen. Before
    0.3.0 these folders were at the top, and a lock file can name a commit from then."""
    moved = f"{MANAGED}/{folder}"
    return moved if (checkout / moved).is_dir() else folder


def listed_files(folder):
    """What a folder holds, without what a computer puts there by itself."""
    return sorted(path for path in folder.iterdir()
                  if not path.name.startswith(".") and path.name != CACHE)


def helen_setup(kind, checkout):
    folder = checkout / shared_folder(checkout, kind.folder)
    if not folder.is_dir():
        sys.exit(f"this helen has no {MANAGED}/{kind.folder}/; take a newer commit with "
                 "--update")
    texts, bundles, pins = {}, {}, {}
    for path in listed_files(folder):
        files = listed_files(path) if path.is_dir() else [path]
        found = {(f"{path.name}/{file.name}" if path.is_dir() else path.stem):
                 file.read_text() for file in files if file.is_file()}
        bundles[path.name if path.is_dir() else path.stem] = list(found)
        texts.update(found)
    if "pins" in kind.defaults:
        pins = read_pins(read_toml(checkout / shared_folder(checkout, "actions") / "pins.toml",
                                   "pins.toml"),
                         "pins.toml")
    setup = Setup("helen", pins, texts, {
        name: place_of(kind, name, text, "helen") for name, text in texts.items()},
        True, bundles)
    setup.version = version_in(checkout / "scripts/helen.py")
    return setup


def repository_setup(kind, checkout, origin):
    """The files of another repository, and the versions that its workflows use."""
    places, pins, texts = kind.find(checkout), {}, {}
    for name, place in list(places.items()):
        file = Path(os.path.realpath(checkout / place))
        if not file.is_relative_to(os.path.realpath(checkout)):
            sys.exit(f"{place} is a link out of {origin}")
        try:
            texts[name] = file.read_text()
        except UnicodeDecodeError:
            del places[name]
    for name in texts if "pins" in kind.defaults else ():
        for use in USES.finditer(texts[name]):
            if not COMMIT.fullmatch(use["ref"]):
                continue
            pin = (use["ref"], (use["note"] or "").strip())
            if pins.setdefault(use["name"], pin)[0] != pin[0]:
                sys.exit(f"{origin} uses two versions of {use['name']}, so there "
                         "is not one to take")
    runs = {name: [] for name in texts}
    if kind.name == "hooks":
        settings = ClaudeSettings(checkout)
        runs = {name: settings.runs_of(place) for name, place in places.items()}
    elif kind.name == "rules":
        places = {name: f".claude/rules/{origin.split('/')[1]}/{name}.md"
                  for name in texts}
    return Setup(origin, pins, texts, places, False, runs=runs)


def written_setup(kind, target, name):
    """A file in the repository that lists the files and versions."""
    path = target.top / name
    table = {key: value for key, value in read_toml(path, name).items()
             # One file can hold the setup of several kinds, so leave out the other lists.
             if key not in {other.listing for other in KINDS.values()}
             - {kind.listing}}
    listed = table.get(kind.listing, {})
    if set(table) - {kind.listing, "pins"} or not isinstance(listed, dict) \
            or not isinstance(table.get("pins", {}), dict):
        sys.exit(f"{name} takes only [pins] and "
                 + ", ".join(f"[{other.listing}]" for other in KINDS.values()
                             if other.find))
    texts = {}
    for entry, place in listed.items():
        file = Path(os.path.realpath(path.parent / str(place)))
        if not file.is_relative_to(os.path.realpath(target.top)):
            sys.exit(f"{name}: {place} is outside the repository")
        try:
            texts[entry] = file.read_text()
        except (OSError, UnicodeDecodeError) as error:
            sys.exit(f"{name}: cannot read {place}: {error}")
    return Setup(name, read_pins(table.get("pins", {}), name), texts, {
        entry: place_of(kind, entry, text, name) for entry, text in texts.items()},
        True)


# ---- actions: the text of a workflow -----------------------------------

def split_template(text):
    """(settings, what the workflow is for, the directives and lines, the
    settings that are free text) of a workflow template. Its `#:` lines are for
    this script, and are not written."""
    settings, about, parts, free = {}, "", [], set()
    # Not splitlines(), which also ends a line at a form feed and others.
    for line in text.removesuffix("\n").split("\n"):
        if not line.startswith("#: "):
            parts.append(("line", line))
            continue
        word = line[3:]
        if word.startswith("about: "):
            about = word[7:]
        elif word.startswith(("path: ", "on: ")):
            continue
        elif word.startswith("needs: "):
            parts.append(("needs", word[7:]))
        elif word.startswith("if "):
            parts.append(("if", word[3:].strip()))
        elif word == "end":
            parts.append(("end", ""))
        else:
            setting = tomllib.loads(word.removeprefix("text "))
            if word.startswith("text "):
                free |= set(setting)
            settings.update(setting)
    return settings, about, parts, free


def chosen_settings(table, defaults, given, free):
    if set(given) - set(defaults):
        sys.exit(f"[{table}] takes only " + ", ".join(defaults))
    for key, value in given.items():
        items = value if isinstance(value, list) else [value]
        if type(value) is not type(defaults[key]) or (
                isinstance(value, list)
                and not all(isinstance(item, str) for item in items)):
            sys.exit(f"[{table}] {key} has the wrong type")
        for item in items:
            # Free text goes only where no shell reads it, or into a comment.
            usable = ("${{" not in item and "-->" not in item
                      and item.replace("\n", "").isprintable()
                      if key in free else
                      not isinstance(item, str) or USABLE.fullmatch(item))
            if isinstance(value, list) and not item.strip():
                usable = False
            if not usable:
                sys.exit(f"[{table}] {key}: {item!r} cannot be used here")
    chosen = {**defaults, **given}
    for key, value in chosen.items():
        if value in ("", []) and (key not in free or value != defaults[key]):
            sys.exit(f"[{table}] has to set `{key}`")
    return chosen


def render(table, text, given):
    """(the file, what is left to do on GitHub)"""
    defaults, _, parts, free = split_template(text)
    settings = chosen_settings(table, defaults, given, free)

    def filled(line):
        indent = line[:len(line) - len(line.lstrip())]

        def value_of(match):
            if match[1] not in settings:
                return match[0]
            value = settings[match[1]]
            if match[1] in free and isinstance(value, str):
                first, *others = value.strip().split("\n")
                return "\n".join([first, *(f"{indent}{other}" if other.strip()
                                           else "" for other in others)])
            return value if isinstance(value, str) else json.dumps(value)
        whole = WHOLE_VALUE.fullmatch(line)
        if whole and whole[2] in settings:
            return whole[1] + json.dumps(settings[whole[2]], ensure_ascii=False)
        return PLACEHOLDER.sub(value_of, line)

    lines, needs, shown = [], [], True
    for kind, word in parts:
        if kind == "if":
            shown = bool(settings[word])
        elif kind == "end":
            shown = True
        elif shown:
            (lines if kind == "line" else needs).append(filled(word))
    return "\n".join(lines) + "\n", needs


def pinned(text, pins):
    """(the text with each action at its pinned version, how many changed)"""
    changed = 0

    def pin(use):
        nonlocal changed
        if use["name"] not in pins:
            return use[0]
        commit, version = pins[use["name"]]
        line = (f"{use['start']}{use['name']}{use['below']}@{commit}"
                + (f" # {version}" if version else ""))
        changed += line != use[0]
        return line
    return USES.sub(pin, text), changed


def loose_uses(text):
    """[(line number, the use)] of each action that is not at a commit."""
    return [(text.count("\n", 0, use.start("name")) + 1,
             f"{use['name']}{use['below']}@{use['ref']}")
            for use in USES.finditer(text) if not COMMIT.fullmatch(use["ref"])]


def workflow_files(top):
    folder = top / WORKFLOWS
    return sorted(path for path in folder.glob("*.y*ml")
                  if path.suffix in (".yml", ".yaml") and path.is_file())


# ---- actions: what a workflow does -------------------------------------

KEY = re.compile(r"(?P<quote>[\"']?)(?P<key>[\w.-]+)(?P=quote):"
                 r"(?:[ \t]+(?P<value>.*))?$")
SECRET = re.compile(r"\bsecrets\.(\w+)")
MESSAGE = re.compile(r"::(error|warning|notice)(?: title=(.*?))?::")
COMMAND = re.compile(r"(?:^|[\s(|;&])((?:gh|nix|git|just|curl|npm|cargo|python3?)"
                     r"(?: [a-z][\w-]*){1,2})")
ISSUE_TITLE = re.compile(r"\btitle=\"([^\"$]+)\"")
SHOWN_VALUE = 400
SHOWN_PLACE = 160


def unquoted(value):
    """A text in double quotes, without them. JSON writes nearly the same."""
    quoted = re.match(r'"(?:[^"\\]|\\.)*"', value)[0]
    try:
        return json.loads(quoted)
    except ValueError:
        return quoted[1:-1]


def leaves(text):
    """[(keys that lead to a value, the value, the number of its list item)] of a
    workflow. This knows the YAML that workflows use, and not all of it."""
    lines, found, stack, item = text.splitlines(), [], [], 0
    position = 0
    while position < len(lines):
        line = lines[position]
        position += 1
        content = line.strip()
        if not content or content.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        while content.startswith("- "):
            item += 1
            indent += len(content) - len(content[2:].lstrip())
            content = content[2:].lstrip()
        match = KEY.match(content)
        while stack and stack[-1][0] >= indent:
            stack.pop()
        keys = [key for _, key in stack]
        if not match:
            found.append((keys, content.strip("\"'"), item))
            continue
        value = (match["value"] or "").strip()
        if value[:1] in ("|", ">"):
            block = []
            while position < len(lines) and (
                    not lines[position].strip() or len(lines[position])
                    - len(lines[position].lstrip()) > indent):
                block.append(lines[position])
                position += 1
            value = "\n".join(block)
        elif value[:1] == '"' and re.match(r'"(?:[^"\\]|\\.)*"', value):
            value = unquoted(value)
        elif value[:1] == "'" and value.find("'", 1) > 0:
            value = re.match(r"'((?:[^']|'')*)'", value)[1].replace("''", "'")
        else:
            value = re.split(r"(?:^|\s)#", value)[0].strip()
        try:
            # A list on one line is the same as one with a line for each item.
            listed = json.loads(value) if value[:1] == "[" else [value]
        except ValueError:
            listed = [value]
        found += [([*keys, match["key"]], str(entry), item) for entry in listed]
        stack.append((indent, match["key"]))
    return found


def behaviors(text):
    """What a workflow does, one line each, to compare it with another one."""
    found, uses = [], {}
    rows = leaves(text)
    for keys, value, item in rows:
        if keys[-1:] == ["uses"]:
            uses[item] = value.split("@")[0]
    for keys, value, item in rows:
        if not keys:
            continue
        short = " ".join(value.split())
        short = short[:SHOWN_VALUE] + ("..." if len(short) > SHOWN_VALUE else "")
        if keys[0] == "on":
            if keys[-1] == "cron":
                found.append(f"cron: {value}")
            for event in re.findall(r"\w+", value) if len(keys) == 1 else keys[1:2]:
                found.append(f"starts on: {event}")
        elif "permissions" in keys:
            where = "every job" if keys[0] == "permissions" else f"job {keys[1]}"
            name = f"{keys[-1]}: " if keys[-1] != "permissions" else ""
            if value:
                found.append(f"permission: {name}"
                             f"{'none' if value == '{}' else value} ({where})")
        elif "matrix" in keys[:-1]:
            if value:
                found.append(f"matrix {keys[-1]}: {short}")
        elif keys[0] == "jobs" and len(keys) == 2:
            found.append(f"job: {keys[1]}")
        elif keys[-1] == "uses":
            found.append(f"action: {uses[item]}")
        elif "with" in keys[:-1]:
            found.append(f"{uses.get(item, '?')} {keys[-1]}: {short}")
        elif keys[-1] == "TITLE":
            found.append(f"issue title: {value}")
        for name in SECRET.findall(value):
            found.append(f"secret: {name}")
        if keys[-1] == "run":
            script = "\n".join(line for line in value.splitlines()
                               if not line.strip().startswith("#"))
            found += [f"message: {kind}: {title or '(no title)'}"
                      for kind, title in MESSAGE.findall(script)]
            found += [f"command: {command}" for command in COMMAND.findall(script)]
            found += [f"issue title: {title}"
                      for title in ISSUE_TITLE.findall(script)]
    return list(dict.fromkeys(found))


def outline(text):
    """The parts of a template: its headings and notes, or the fields of a form."""
    if "\nbody:" not in text and re.search(r"^## ", text, re.M):
        return ([f"section: {name}" for name in re.findall(r"^## (.+)$", text, re.M)]
                + [f"note: {' '.join(note.split())}" for note
                   in re.findall(r"<!--(.*?)-->", text, re.S)
                   if "Written by `helen.py" not in note])
    found, fields = [], []
    for keys, value, _ in leaves(text):
        short = " ".join(value.split())
        if keys[:1] != ["body"]:
            if value:
                found.append(f"{' '.join(keys)}: {short}")
        elif keys[1:] == ["type"]:
            fields.append([value, []])
        elif fields and keys[1:] == ["id"]:
            fields[-1][0] += f" {value}"
        elif fields and value:
            fields[-1][1].append(f"{keys[-1]}: {short}")
    return found + [f"field {name}, {part}" for name, parts in fields
                    for part in parts or ["with nothing set"]]


def major(version):
    match = re.match(r"v?(\d+)(?:\.|$)", version)
    return match[1] if match and len(match[1]) < 4 else None


# ---- hooks: the settings of Claude Code --------------------------------

def real_place(top, place):
    """The path from the top, with the links to its folder followed, so that git and
    the lock know it by the name of the file and not of a link."""
    top = Path(os.path.realpath(top))
    path = Path(os.path.realpath((top / place).parent)) / Path(place).name
    if not path.is_relative_to(top):
        sys.exit(f"{place} is outside the repository, through a link")
    return str(path.relative_to(top))


class ClaudeSettings:
    """The settings file that a repository shares, and the hooks in it."""

    def __init__(self, top):
        self.top = Path(top)
        self.path = Path(os.path.realpath(top / SETTINGS))
        if not self.path.is_relative_to(os.path.realpath(top)):
            sys.exit(f"{SETTINGS} is outside the repository, through a link")
        self.shown = str(self.path.relative_to(os.path.realpath(top)))
        self.text = self.path.read_text() if self.path.is_file() else ""
        try:
            self.data = json.loads(self.text or "{}")
            for groups in self.data.get("hooks", {}).values():
                for group in groups:
                    if not isinstance(group.get("matcher") or "", str):
                        raise TypeError("a matcher is not text")
                    for hook in group.get("hooks", []):
                        hook.get("command")
        except (ValueError, AttributeError, TypeError) as error:
            sys.exit(f"cannot read {self.shown}: {error}")

    def all_off(self):
        """What to tell the user when no hook runs, or ""."""
        return (f"{self.shown} turns every hook off, with `disableAllHooks`"
                if self.data.get("disableAllHooks") is True else "")

    def commands(self, place):
        """[(event, group, hook)] of the hooks that run this file."""
        file = os.path.realpath(self.top / place)
        return [(event, group, hook)
                for event, groups in self.data.get("hooks", {}).items()
                for group in groups for hook in group.get("hooks", [])
                # The folder in the command can be a link to the one of the file.
                if any(os.path.realpath(self.top / named) == file for named
                       in NAMED_FILE.findall(str(hook.get("command"))))]

    def runs_of(self, place):
        return [(event, group.get("matcher") or "", hook.get("timeout", 0))
                for event, group, hook in self.commands(place)]

    def has(self, place, event, tools):
        """Whether the file runs on the event, for each of the tools."""
        matchers = [group.get("matcher") or "" for found, group, _
                    in self.commands(place) if found == event]
        return bool(matchers) and all(
            any(matcher in ("", "*", tool) or matches(matcher, tool)
                for matcher in matchers) for tool in tools.split("|"))

    def add(self, place, event, tools, seconds):
        groups = self.data.setdefault("hooks", {}).setdefault(event, [])
        group = next((group for group in groups
                      if (group.get("matcher") or "") == tools), None)
        if group is None:
            group = {**({"matcher": tools} if tools else {}), "hooks": []}
            groups.append(group)
        group.setdefault("hooks", []).append(
            {"type": "command", "command": f'"$CLAUDE_PROJECT_DIR/{place}"',
             **({"timeout": seconds} if seconds else {})})

    def drop(self, place):
        """Take out what runs a file that goes, because each call would fail."""
        for event, group, hook in self.commands(place):
            group["hooks"].remove(hook)
            if not group["hooks"]:
                self.data["hooks"][event].remove(group)
            if not self.data["hooks"][event]:
                del self.data["hooks"][event]
        if self.data.get("hooks") == {}:
            del self.data["hooks"]

    def write(self):
        indent = re.search(r"^( +)\S", self.text, re.M)
        text = json.dumps(self.data, indent=len(indent[1]) if indent else 2,
                          ensure_ascii=False) + "\n"
        if self.data != json.loads(self.text or "{}"):
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(text)
            print(f"wrote {self.shown}")


def matches(matcher, tool):
    try:
        return bool(re.fullmatch(matcher, tool))
    except re.error:
        return False


def when(event, tools):
    return f"{event} ({tools})" if tools else event


# ---- actions: one repository -------------------------------------------

class Managed:
    """One kind's table in a repository's config.toml, and what sync recorded."""

    def __init__(self, target, kind):
        self.target, self.kind = target, kind
        self.lock_file = target.folder / f"{kind.name}-lock.json"
        config = read_toml(target.folder / "config.toml", "config.toml")
        self.table = config.get(kind.name)
        self.lock = read_lock(self.lock_file)

    def read(self):
        table, kind, shown = self.table, self.kind, f"[{self.kind.name}]"
        if not isinstance(table, dict):
            sys.exit(f"config.toml has no {shown} table")
        # A key of the kind can have a table as its value, as `extensions` of [portals].
        self.settings = {key: value for key, value in table.items()
                         if isinstance(value, dict)
                         and not isinstance(kind.defaults.get(key), dict)}
        plain = {key: value for key, value in table.items()
                 if key not in self.settings}
        if set(plain) - set(kind.defaults):
            sys.exit(f"{shown} takes only " + ", ".join(kind.defaults)
                     + f", and a table for each {kind.word}")
        names = plain.get(kind.listing, [])
        if not isinstance(names, list) or not all(
                isinstance(name, str) and SKILL_NAME.fullmatch(name)
                for name in names):
            sys.exit(f"{shown} `{kind.listing}` must be a list of {kind.word} names")
        for key, value in plain.items():
            if type(value) is not type(kind.defaults[key]) or (
                    isinstance(value, list)
                    and not all(isinstance(item, str) for item in value)):
                sys.exit(f"{shown} {key} has the wrong type")
        for name in set(self.settings) - set(names):
            sys.exit(f"[{kind.name}.{name}] is for a {kind.word} that is not listed")
        chosen = {"source": "helen", "ref": "main", "trusted": [], **kind.defaults,
                  **plain}
        self.names = chosen[kind.listing]
        self.source, self.ref = chosen["source"], chosen["ref"]
        self.trusted, self.pins = chosen["trusted"], chosen.get("pins", False)
        if self.source.startswith("-") or self.ref.startswith("-"):
            sys.exit(f"{shown} source and ref cannot start with -")

    def owner(self):
        url = subprocess.run(["git", "remote", "get-url", "origin"],
                             cwd=self.target.top, capture_output=True, text=True)
        match = re.search(r"github\.com[:/]([\w.-]+)/", url.stdout)
        return match[1].lower() if match else None

    def edited(self):
        rows = []
        for shown, known in self.lock.get("files", {}).items():
            path = self.target.top / shown
            if not path.is_file():
                rows.append(f"missing: {shown}")
            elif digest(path) != known:
                rows.append(f"edited: {shown}")
        return rows

    def problems(self):
        """What `check` finds."""
        shown, command = f"[{self.kind.name}]", f"run {self.kind.name} sync"
        if not isinstance(self.table, dict):
            return [f"{shown} in config.toml is not a table"]
        if not self.lock:
            return [f"{shown} was never synced; {command}"]
        self.read()
        found = self.edited()
        if self.lock.get("config") != self.table:
            found.append(f"{shown} changed since the last sync; {command}")
        if not self.lock.get("commit") and not self.source.endswith(".toml") \
                and self.source != HERE:
            found.append(f"{shown} was synced from uncommitted edits; land them "
                         f"and {command} --update")
        # ManagedPortals finds its own stale files, for each portal.
        if self.source == HERE and self.kind.name != "portals":
            found += self.stale()
        if self.pins:
            for path in workflow_files(self.target.top):
                found += self.pin_problems(path)
        if self.lock.get("runs"):
            settings = ClaudeSettings(self.target.top)
            found += filter(None, [settings.all_off()])
            for place, runs in self.lock["runs"].items():
                found += [f"{Path(place).name} does not run on {when(event, tools)}, "
                          f"by {settings.shown}; {command}"
                          for event, tools, _ in runs
                          if not settings.has(place, event, tools)]
                if runs and not os.access(self.target.top / place, os.X_OK):
                    found.append(f"{place} is not executable")
        return found

    def findings(self):
        """What a person has to decide, and what is no problem. Only portals have it."""
        return []

    def pin_problems(self, path):
        text, shown = path.read_text(), path.relative_to(self.target.top)
        found = [f"{shown}:{number}: {use} is not pinned to a commit"
                 for number, use in loose_uses(text)]
        known = self.lock.get("pins", {})
        for use in USES.finditer(text):
            if COMMIT.fullmatch(use["ref"]) and use["name"] in known \
                    and known[use["name"]][0] != use["ref"]:
                found.append(f"{shown}: {use['name']} is not at the version in "
                             "the lock; run actions sync")
        return found

    def stale(self):
        """What a sync would change, when the source is this repository itself."""
        setup, wanted, runs = own_setup(self.kind, self.target.top), {}, {}
        for name in self.names:
            for entry in setup.bundles.get(name, []):
                place = real_place(self.target.top, setup.places[entry])
                text = file_text(name, entry, setup, self)[0].encode()
                wanted[place] = hashlib.sha256(text).hexdigest()
                runs[place] = [list(run) for run in setup.runs[entry]]
        known, ran = self.lock.get("files", {}), self.lock.get("runs", {})
        return [f"changed since the last sync: the source of {place}; run {self.kind.name} sync"
                for place in sorted({*wanted, *known})
                if wanted.get(place) != known.get(place)
                or runs.get(place, []) != ran.get(place, [])]


def own_setup(kind, top):
    """The files of a repository that installs what it shares, as helen does."""
    setup = helen_setup(kind, top)
    setup.origin = f"this repository's {shared_folder(top, kind.folder)}/"
    setup.version, setup.here = "", True
    return setup


def load_setup(managed, args, scratch):
    """(what the source holds, its commit or None)"""
    target, source, kind = managed.target, managed.source, managed.kind
    if source == HERE:
        if args.source_dir:
            sys.exit("--from is for a source that is a repository")
        return own_setup(kind, target.top), None
    if source.endswith(".toml"):
        if args.source_dir:
            sys.exit("--from is for a source that is a repository")
        return written_setup(kind, target, source), None
    if source != "helen":
        if not REPOSITORY.fullmatch(source):
            sys.exit(f"[{kind.name}] source is \"helen\", \"{HERE}\", \"owner/name\" or a "
                     f".toml file, and not {source!r}")
        if source.split("/")[0].lower() != managed.owner() \
                and source not in managed.trusted:
            sys.exit(f"{source} belongs to another owner, who could change what "
                     "runs here. Read what you would take from it, and then add "
                     f"it to `trusted` in [{kind.name}]")
    if args.source_dir:
        checkout, commit = local_source(args.source_dir)
    else:
        same = managed.lock.get("source") == source
        update = args.update or not same
        checkout, commit = clone(
            target.source if source == "helen" else f"https://github.com/{source}",
            managed.ref if source != "helen" else target.ref,
            None if update else managed.lock.get("commit"), scratch)
    return (helen_setup(kind, checkout) if source == "helen"
            else repository_setup(kind, checkout, source)), commit


class Plan:
    """What sync would write, and what the repository has that would change."""

    def __init__(self, managed, args):
        self.managed = managed
        with tempfile.TemporaryDirectory() as scratch:
            self.setup, self.commit = load_setup(managed, args, scratch)
        self.places = {name: real_place(managed.target.top, place)
                       for name, place in self.setup.places.items()}
        at_locked_commit = managed.lock and not args.update and not args.source_dir
        # Another source than the one of the lock file is read at its newest commit.
        self.at_locked_commit = at_locked_commit \
            and managed.lock.get("source") == managed.source
        self.texts, self.needs = self.wanted_files(at_locked_commit)
        owned = managed.lock.get("files", {})
        self.replaced = [
            name for name in self.texts if self.shown(name) not in owned
            and (self.path(name).exists() or self.path(name).is_symlink())]
        # What sync wrote before, and would change or remove now.
        self.rewritten = [
            name for name, text in self.texts.items() if self.shown(name) in owned
            and self.path(name).is_file()
            and self.path(name).read_text(errors="replace") != text]
        self.removed = sorted(set(owned) - set(map(self.shown, self.texts)))
        self.notes = {"actions": self.version_notes, "rules": self.rule_notes,
                      "templates": self.template_notes, "checks": self.check_notes}.get(
                          managed.kind.name, list)()
        self.versions = self.version_changes() if managed.pins else []
        self.runs, self.added, self.claude = {}, [], None
        if managed.kind.name == "hooks":
            self.plan_hooks()

    def wanted_files(self, at_locked_commit):
        """({file: what to write}, what is left to do on GitHub) for each name in the
        list, or a refusal."""
        texts, needs = {}, []
        for name in self.managed.names:
            if name not in self.setup.bundles:
                sys.exit(f"{self.setup.origin} has no {self.managed.kind.word} named {name}"
                         + (". --update takes its newest commit" if at_locked_commit
                            else ""))
            check_settings(name, self.setup, self.managed)
            for entry in self.setup.bundles[name]:
                texts[entry], left = file_text(name, entry, self.setup, self.managed)
                needs += left
        return texts, needs

    def plan_hooks(self):
        """When Claude Code runs each script, and the entries that its settings lack."""
        self.check_neighbors()
        self.claude = ClaudeSettings(self.managed.target.top)
        self.runs = {self.shown(name): self.setup.runs[name] for name in self.texts}
        self.added = [(place, *run) for place, runs in self.runs.items()
                      for run in runs if not self.claude.has(place, *run[:2])]
        if self.runs and self.claude.all_off():
            self.notes = [*self.notes, self.claude.all_off()]

    def check_neighbors(self):
        """Refuse a script that uses one beside it which is not listed."""
        for name, text in self.texts.items():
            code = "\n".join(line for line in text.splitlines()
                             if not line.lstrip().startswith("#"))
            for other in set(self.setup.texts) - set(self.texts):
                file = Path(self.setup.places[other])
                if not self.setup.filled and re.search(
                        rf"(?<![\w-]){re.escape(file.name)}(?![\w-])"
                        rf"|^\s*(?:import|from) {re.escape(file.stem)}\b", code, re.M):
                    sys.exit(f"{name} uses {file.name}, so list {other} too")

    def rule_notes(self):
        """The rules of the repository with the name of a shared one."""
        top, written = self.managed.target.top, set(map(self.shown, self.texts))
        names = {Path(shown).name for shown in written}
        own = {real_place(top, path.relative_to(top)) for folder in RULE_FOLDERS
               for path in (top / folder).rglob("*.md") if path.name in names}
        return [f"{place} is about the same as a shared rule: take out what both say"
                for place in sorted(own - written)]

    def check_notes(self):
        """The files elsewhere in the repository with the name of a shared check."""
        written = set(map(self.shown, self.texts))
        tracked = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True,
                                 cwd=self.managed.target.top, errors="replace")
        return [f"{place} has the name of a shared check: if it is an older copy, delete "
                "it and its tests, and change what runs it"
                for place in tracked.stdout.split("\0") if place not in written
                and Path(place).name in {Path(shown).name for shown in written}]

    def shown(self, name):
        return self.places[name]

    def path(self, name):
        return self.managed.target.top / self.shown(name)

    def version_changes(self):
        """[(file, action, old version, new version, uses)] in the workflows that
        sync does not write, without the versions that sync set there before."""
        written, known = set(map(self.path, self.texts)), \
            self.managed.lock.get("pins", {})
        counted = {}
        for path in workflow_files(self.managed.target.top):
            if path in written:
                continue
            for use in USES.finditer(path.read_text()):
                name, ref = use["name"], use["ref"]
                commit, version = self.setup.pins.get(name, (ref, ""))
                if ref in (commit, known.get(name, [None])[0]):
                    continue
                old = ((use["note"] or "").strip() or ref[:12]
                       if COMMIT.fullmatch(ref) else ref)
                row = (path, name, old, version or commit[:12])
                counted[row] = counted.get(row, 0) + 1
        return [(*row, count) for row, count in counted.items()]

    def key(self):
        """Names what the repository has now, and what it would get. "" when sync
        changes only what it wrote itself."""
        added = self.added if self.claude and self.claude.text else []
        if not self.replaced and not self.versions and not added:
            return ""
        parts = [[name, digest(self.path(name)), self.texts[name]]
                 for name in self.replaced]
        parts += [[str(path), digest(path), name, new]
                  for path, name, _, new, _ in self.versions]
        parts += [[self.claude.text, *run] for run in added]
        return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:10]

    def template_notes(self):
        """The other templates for a pull request that GitHub can take instead."""
        if "pull-request" not in self.texts:
            return []
        return [f"{path.relative_to(self.managed.target.top)} is a template for "
                "pull requests too, and GitHub uses one of them: delete it"
                for path in pull_request_templates(self.managed.target.top)
                if path != self.path("pull-request")]

    def version_notes(self):
        """What to say when Dependabot changes the same versions."""
        for name in ("dependabot.yml", "dependabot.yaml"):
            path = self.managed.target.top / ".github" / name
            text = path.read_text() if path.is_file() else ""
            if "github-actions" not in text:
                continue
            problem = (f"Dependabot changes the versions of actions too (.github/{name}"
                       "), and `check` fails on its pull requests. ")
            # With no pins it can keep every workflow but the ones that sync writes.
            left = [shown for shown in map(self.shown, self.texts) if shown not in text]
            if self.managed.pins:
                return [problem
                        + "Take github-actions out of it, or set `pins = false`"]
            if left:
                return [problem + "There, add " + " and ".join(
                    f'"{shown}"' for shown in left) + " to `exclude-paths`"]
        return []


def show_change(old, new):
    for line in difflib.unified_diff(old.splitlines(), new.splitlines(), "old", "new",
                                     lineterm="", n=1):
        print(f"    {line}")


def show_comparison(plan, name):
    managed, shown = plan.managed, plan.shown(name)
    # A link can lead to nothing.
    texts = (plan.path(name).read_text(errors="replace")
             if plan.path(name).exists() else ""), plan.texts[name]
    describe = {"actions": behaviors, "templates": outline}.get(managed.kind.name)
    old, new = map(describe, texts) if describe else ([], [])
    gone = [line for line in old if line not in new]
    print(f"{shown} would be replaced by the one from {plan.setup.origin}")
    if describe:
        print("  only in this repository's:")
        for line in gone or ["(nothing)"]:
            print(f"  - {line}")
        print("  only in the new one:")
        for line in [line for line in new if line not in old] or ["(nothing)"]:
            print(f"  + {line}")
    if describe is not behaviors:
        print("  the whole change:")
        show_change(*texts)
        name_sections(managed.target, gone)
    name_places(managed.target, shown, gone)


def name_places(target, shown, gone):
    """Say where the repository names the old file, or an issue title or a branch that
    goes with it."""
    terms = [Path(shown).name]
    for line in gone:
        kind, _, value = line.partition(": ")
        if (kind == "issue title" or kind.endswith(" branch")) and "$" not in value:
            terms.append(value)
    listed = subprocess.run(
        ["git", "grep", "-nIF", *(word for term in terms for word in ("-e", term)),
         "--", ".", f":(exclude){shown}",
         f":(exclude){target.folder.relative_to(target.top)}"],
        cwd=target.top, capture_output=True, text=True, errors="replace")
    places = listed.stdout.splitlines()
    if places:
        print("  named in, so read whether it stays true:")
        for place in places:
            print(f"    {place[:SHOWN_PLACE]}")


def name_sections(target, gone):
    """Say which skill settings name a section that goes."""
    config = read_toml(target.folder / "config.toml", "config.toml")
    for table, key in (("handoff", "sections"), ("propose-issue", "headings")):
        for section in config.get(table, {}).get(key, []):
            if f"section: {section}" in gone:
                print(f"  [{table}] in config.toml names the section {section}")


def each_repository(function):
    """The command, for every --repo that was given."""
    def command(args):
        places, worst = args.repo or ["."], 0
        for place in places:
            if len(places) > 1:
                print(f"== {place}", flush=True)
            try:
                status = function(argparse.Namespace(**{**vars(args),
                                                        "repo": place}))
            except SystemExit as stop:
                if len(places) == 1:
                    raise
                print(stop.code)
                status = 1
            worst = max(worst, status)
        return worst
    return command


def cmd_compare(args):
    managed = Managed(Target(args.repo), args.kind)
    managed.read()
    plan = Plan(managed, args)
    for name in plan.replaced:
        show_comparison(plan, name)
    for path, name, old, new, count in plan.versions:
        jump = ", another major version" if None not in (major(old), major(new)) \
            and major(old) != major(new) else ""
        print(f"{path.relative_to(managed.target.top)}: {name} {old} -> {new}{jump}"
              + (f" ({count} uses)" if count > 1 else ""))
    for place, event, tools, _ in plan.added:
        print(f"{plan.claude.shown} would run {Path(place).name} on "
              + when(event, tools))
    for name in plan.rewritten:
        print(f"{plan.shown(name)}, which sync wrote, would change:")
        show_change(plan.path(name).read_text(errors="replace"), plan.texts[name])
    for shown in plan.removed:
        print(f"{shown}, which sync wrote, would be removed")
    for note in plan.notes:
        print(note)
    if plan.key():
        command = managed.kind.name
        print("\nRead the old file too: this reads its text and does not know all "
              f"of it.\nA setting can keep what it has (`{command} list` has them). "
              f"To go on, run {command} sync\nwith the same options and --seen "
              + plan.key())
    elif plan.rewritten or plan.removed:
        print(f"\nTo go on, run {managed.kind.name} sync with the same options. It needs "
              "no key,\nbecause it changes only what sync wrote")
    else:
        print("nothing that this repository has changes")
    return 0


def check_allowed(plan, seen):
    """Refuse a plan that changes what the repository has, when nobody has read it or
    git could not give it back."""
    target, command = plan.managed.target, plan.managed.kind.name
    if plan.key() and seen != plan.key():
        sys.exit("this changes what this repository has: "
                 + ", ".join(dict.fromkeys(
                     [*map(plan.shown, plan.replaced),
                      *(str(path.relative_to(target.top))
                        for path, *_ in plan.versions),
                      *([plan.claude.shown] if plan.added else [])]))
                 + f"\nRun {command} compare with the same options, read it, and "
                 "pass the key that it prints with --seen")
    for name in plan.replaced:
        if not_in_git(plan.path(name)):
            sys.exit(f"refusing to replace {plan.shown(name)}: the last commit "
                     "does not hold it as it is")
    if plan.added and plan.claude.text and not_in_git(plan.claude.path):
        sys.exit(f"refusing to change {plan.claude.shown}: the last commit does not "
                 "hold it as it is")


def remove_unlisted(plan):
    """Remove the files that sync wrote before and that are not listed any more."""
    owned = set(plan.managed.lock.get("files", {}))
    for shown in sorted(owned - {plan.shown(name) for name in plan.texts}):
        (plan.managed.target.top / shown).unlink(missing_ok=True)
        if plan.claude:
            plan.claude.drop(shown)
        print(f"removed {shown}, which is not listed any more")


def write_files(plan):
    for name, text in plan.texts.items():
        path, link = plan.path(name), ""
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink():
            # Writing through it would change the file that it leads to, which can be
            # outside the repository (§21).
            link = os.readlink(path)
            path.unlink()
        if not path.is_file() or path.read_text() != text:
            path.write_text(text)
            print(f"wrote {plan.shown(name)}")
        if text.startswith("#!"):
            path.chmod(path.stat().st_mode | 0o111)
        if link:
            print(f"  it was a link to {link}, which is still there"
                  if (path.parent / link).exists() else f"  it was a link to {link}")
        elif name in plan.replaced:
            print(f"  to read the old one, run git show HEAD:{plan.shown(name)}")


def write_lock(plan):
    managed = plan.managed
    managed.lock_file.write_text(json.dumps({
        "source": managed.source,
        # The commit of files from this repository would be the one that is being written.
        **({} if managed.source == HERE else {
            "commit": plan.commit,
            **({"version": plan.setup.version} if plan.setup.version else {}),
            **compared(managed.lock, plan.at_locked_commit)}), "config": managed.table,
        "pins": plan.setup.pins, **({"runs": plan.runs} if plan.runs else {}),
        "files": {plan.shown(name): digest(plan.path(name))
                  for name in sorted(plan.texts)}}, indent=2) + "\n")


def check_not_older(managed, setup, force):
    """Refuse files from an older version of helen than the one that wrote these."""
    if managed.source == "helen" and managed.lock.get("source") == "helen" and not force:
        older = older_helen(managed.lock.get("version", ""), setup.version)
        if older:
            sys.exit(f"refusing to replace what is newer:\n  {older[0]}\nTo go back to an "
                     f"older version, run {managed.kind.name} sync with --force")


def cmd_write(args):
    target, command = Target(args.repo), args.kind.name
    managed = Managed(target, args.kind)
    managed.read()
    edits = managed.edited()
    if edits and not args.force:
        sys.exit("refusing to overwrite:\n  " + "\n  ".join(edits)
                 + f"\nPut the change in the source or in [{command}], then run "
                 f"{command} sync with --force")
    plan = Plan(managed, args)
    check_not_older(managed, plan.setup, args.force)
    check_allowed(plan, args.seen)
    # Nothing is refused from here on.
    remove_unlisted(plan)
    write_files(plan)
    if managed.pins:
        pin_own_workflows(target, set(map(plan.path, plan.texts)), plan.setup.pins)
    if plan.claude:
        for run in plan.added:
            plan.claude.add(*run)
        plan.claude.write()
    write_lock(plan)
    # A list in this repository has no commit of its own.
    version = f" {plan.commit[:12]}" if plan.commit else ""
    if plan.commit or managed.source == HERE or managed.source.endswith(".toml"):
        origin = plan.setup.origin + version
    else:
        origin = "uncommitted edits"
    print(f"synced {len(managed.names)} {managed.kind.word}(s) from {origin}")
    if plan.claude and plan.rewritten:
        print("left to do: read what changed in the hooks, because Claude Code runs them "
              "from now on: git diff -- "
              + shlex.join(plan.shown(name) for name in plan.rewritten))
    for need in [*plan.needs, *plan.notes]:
        print(f"left to do: {need}")
    return 0


def check_settings(name, setup, managed):
    given = managed.settings.get(name, {})
    if given and not setup.filled:
        sys.exit(f"{name} is a copy from {setup.origin}, which takes no settings")
    known = [key for entry in setup.bundles[name]
             for key in split_template(setup.texts[entry])[0]] if given else []
    if set(given) - set(known):
        sys.exit(f"[{managed.kind.name}.{name}] takes only "
                 + (", ".join(known) or "its name in the list"))


def file_text(name, entry, setup, managed):
    """(what to write, what is left to do on GitHub)"""
    text, needs = setup.texts[entry], []
    if setup.filled:
        known = split_template(text)[0]
        text, needs = render(f"{managed.kind.name}.{name}", text, {
            key: value for key, value in managed.settings.get(name, {}).items()
            if key in known})
    if managed.kind.name == "actions":
        if not setup.filled and OWN_FILE.search(text):
            sys.exit(f"{setup.origin}'s {name} uses a file of its own repository, "
                     "which is not copied")
        text, _ = pinned(text, setup.pins)
        loose = loose_uses(text)
        if loose:
            sys.exit(f"{name}: {loose[0][1]} is not pinned to a commit in "
                     f"{setup.origin}")
    return with_note(text, setup, entry, managed.kind), needs


def with_note(text, setup, name, kind):
    """The text, with a comment on top that says where to change it."""
    lines = (f"Written by `helen.py {kind.name} sync` from {setup.origin}, by "
             f"[{kind.name}] in helen's",
             "config.toml. Change it there: `helen.py check` fails on an edit here.")
    if setup.here:
        lines = (f"Written by `helen.py {kind.name} sync` from {setup.origin}. Edit the",
                 "file there, and run that command: `helen.py check` fails on an edit here.")
    if setup.places[name].endswith(".md"):
        note = f"<!-- {lines[0]}\n{lines[1]} -->\n"
        first = re.match(r"---\n.*?\n---\n", text, re.S)
    else:
        note = "".join(f"# {line}\n" for line in lines)
        first = re.match(r"#!.*\n", text)
    # What starts a rule or a script has to stay its first line.
    end = first.end() if first else 0
    return text[:end] + note + text[end:]


def pin_own_workflows(target, written, pins):
    for path in workflow_files(target.top):
        if path in written:
            continue
        shown, text = path.relative_to(target.top), path.read_text()
        text, changed = pinned(text, pins)
        if changed:
            path.write_text(text)
            print(f"pinned {changed} use(s) in {shown}")
        for number, use in loose_uses(text):
            print(f"left to do: {shown}:{number}: {use} is not pinned to a commit, "
                  "and the source has no version of it")


def cmd_verify(args):
    managed = managed_for(Target(args.repo), args.kind)
    managed.read()
    problems = managed.problems()
    for problem in problems:
        print(problem)
    if not problems:
        print(f"ok: {len(managed.names)} {managed.kind.word}(s) from "
              f"{managed.source}")
    for row in managed.findings():
        print("\n" + row)
    return 1 if problems else 0


def cmd_offer(args):
    setup = helen_setup(args.kind, own_checkout())
    for name, entries in setup.bundles.items():
        settings, about, free = {}, "", set()
        for entry in entries:
            more, said, _, text_keys = split_template(setup.texts[entry])
            settings, about, free = {**settings, **more}, about or said, \
                free | text_keys
        print(f"{name}\n  {about}")
        for key, value in settings.items():
            print(f"    {key} = {json.dumps(value)}"
                  + ("  (has to be set)" if value in ("", [])
                     and key not in free else ""))
        if args.kind.name == "portals":
            print("    rules: " + ", ".join(
                rule.partition(".")[2] for rule in portals_in(setup.texts[name])))
    if setup.pins:
        print("versions")
    for name, (_, version) in setup.pins.items():
        print(f"  {name} {version}")
    return 0


# ---- portals: reading the markers --------------------------------------

# The version of https://github.com/NireBryce/text-portal/blob/main/SPEC.md that this
# follows. helen writes portals only in markdown, so it reads no other comments. The word in
# a marker is `block`, because the specification has it.
PORTALS = 1
_PART = r"[A-Za-z0-9_](?:[A-Za-z0-9_-]*[A-Za-z0-9_])?"
PORTAL_NAME = re.compile(rf"{_PART}(?:\.{_PART})*")
MARKER = re.compile(r"[ \t]*<!--[ \t]*(?P<end>/?)block:(?P<rest>.*)")
FIELD = re.compile(r'([a-z][a-z0-9-]*)="([^"]*)"(?=[ \t]|$)')
SOURCE_NOTE = re.compile(r"--[ \t]+from[ \t]+([^ \t;]+)[ \t]*(?:;|$)")
FENCE = re.compile(r" {0,3}(`{3,}(?=[^`]*$)|~{3,})")


class PortalError(ValueError):
    """The first error in a file. `code` is its name in the specification."""

    def __init__(self, code, line, message):
        super().__init__(f"line {line}: {message}")
        self.code, self.line = code, line


class Portal:
    """A portal's text is the lines from `first` to `last`, counted from 1, without the
    markers. An empty one has `first` == `last` + 1."""

    def __init__(self, name, first, last, parent, source):
        self.name, self.first, self.last = name, first, last
        self.parent, self.source = parent, source


def lines_of(text):
    # Not splitlines(), which also ends a line at a form feed and others.
    return [line.removesuffix("\r") for line in text.removesuffix("\n").split("\n")]


def markers_in(lines):
    """(line number, whether it is an end marker, name, what follows the name)"""
    fence = ""
    for number, line in enumerate(lines, 1):
        if fence:
            if re.fullmatch(rf" {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*", line):
                fence = ""
            continue
        opened = FENCE.match(line)
        if opened:
            fence = opened[1]
            continue
        marker = MARKER.match(line)
        name, rest = re.match(r"([^ \t]*)(.*)", marker["rest"].partition("-->")[0]
                              ).groups() if marker else ("", "")
        if not name:
            continue
        if not PORTAL_NAME.fullmatch(name):
            raise PortalError("bad-name", number, f"{name!r} cannot be the name of a portal")
        yield number, bool(marker["end"]), name, rest.strip(" \t")


def source_in(number, name, rest):
    """The file that a start marker names, or None."""
    fields = {}
    while match := FIELD.match(rest):
        if match[1] in fields:
            raise PortalError("bad-field", number, f"portal {name} has {match[1]} twice")
        fields[match[1]] = match[2]
        rest = rest[match.end():].lstrip(" \t")
    if rest.startswith("source=") or fields.get("source") == "":
        raise PortalError("bad-field", number,
                          f'portal {name}: write the source as source="path"')
    note = SOURCE_NOTE.match(rest)
    if note and fields.get("source", note[1]) != note[1]:
        raise PortalError("conflicting-source", number, f"portal {name} names two sources")
    return fields.get("source", note[1] if note else None)


def portals_in(text):
    """{name: Portal} of a markdown file. PortalError at its first error."""
    opened, found = {}, {}
    for number, is_end, name, rest in markers_in(lines_of(text)):
        if not is_end:
            if name in opened or name in found:
                raise PortalError("duplicate-name", number, f"portal {name} starts twice")
            opened[name] = number, source_in(number, name, rest)
            continue
        if name not in opened:
            raise PortalError("end-without-start", number, f"portal {name} has no start")
        start, source = opened.pop(name)
        for other in found.values():
            if other.first <= start <= other.last:
                raise PortalError("overlap", number, f"portal {name} starts inside portal "
                                  f"{other.name} and ends after it")
        # A portal that began earlier and is still open is around this one, or overlaps it,
        # which its own end marker shows.
        around = [outer for outer, (line, _) in opened.items() if line < start]
        found[name] = Portal(name, start + 1, number - 1, around[-1] if around else None,
                             source)
    for name, (number, _) in opened.items():
        raise PortalError("start-without-end", number, f"portal {name} has no end")
    return found


def bare(text):
    """The lines in the form in which two texts are compared."""
    lines = [line.rstrip(" \t") for line in lines_of(text)]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return lines


BLOCK_START = re.compile(r"([ \t]*)(?:[-*+]|\d+[.)]|#{1,6}|\|)(?:\s|$)")


def paragraphs(text):
    """[(the paragraph in the form in which two texts are compared, its first line, its last
    line)], with lines counted from 0. A paragraph, a list item, a heading and a row of a
    table are each one, however their words are wrapped. Each line of a block of code is one,
    as it is."""
    found, fence, open_, verbatim, listed = [], "", False, False, False
    for number, line in enumerate(lines_of(text)):
        words, opened = line.split(), FENCE.match(line.lstrip(" \t"))
        if fence or opened:
            found.append((line.rstrip(" \t"), number, number))
            if not fence:
                fence = opened[1]
            elif re.fullmatch(rf"[ \t]*{re.escape(fence[0])}{{{len(fence)},}}[ \t]*", line):
                fence = ""
            open_ = False
            continue
        if not words or MARKER.match(line):
            open_ = False
            continue
        item = BLOCK_START.match(line)
        indented_code = line.startswith(("    ", "\t"))
        if not open_:
            # Indented by 4 after a blank line and outside a list, it is code, whose lines
            # matter, also when one starts like a list item.
            verbatim = indented_code and not (item and listed)
        if item and not verbatim and not line.lstrip().startswith(("#", "|")):
            listed = True
        elif not open_ and not line.startswith((" ", "\t")):
            listed = False
        if item or not open_ or verbatim:
            # The indent says which list item a paragraph is part of.
            indent = line[:len(line) - len(line.lstrip(" \t"))]
            key = line.rstrip(" \t") if verbatim else indent + " ".join(words)
            found.append((key, number, number))
        else:
            key, first, _ = found[-1]
            found[-1] = (f"{key} {' '.join(words)}", first, number)
        # A heading and a row of a table end with their line, and so does a hard line break.
        broken = line.endswith(("  ", "\\"))
        if broken and not verbatim:
            key, first, last = found[-1]
            found[-1] = (key.removesuffix("\\") + "\\", first, last)
        open_ = not (broken or item and line.lstrip().startswith(("#", "|")))
    return found


def paragraph_texts(text):
    return [key for key, _, _ in paragraphs(text)]


def same_text(one, other):
    """By line, as the specification of text portals compares."""
    return bare(one) == bare(other)


def same_words(one, other):
    """Whether two texts say the same, also when their lines are wrapped differently."""
    return paragraph_texts(one) == paragraph_texts(other)


def text_in(text, portal):
    return "\n".join(lines_of(text)[portal.first - 1:portal.last])


def without_markers(text):
    lines = lines_of(text)
    marked = {number for number, *_ in markers_in(lines)}
    return "\n".join(line for number, line in enumerate(lines, 1) if number not in marked)


def text_digest(text):
    """Of the lines, for a source file: a new wrapping changes what sync would write."""
    return hashlib.sha256("\n".join(bare(text)).encode()).hexdigest()


def meaning_digest(text):
    """Of the paragraphs, for a decision: a new wrapping does not open it again."""
    return hashlib.sha256("\n".join(paragraph_texts(text)).encode()).hexdigest()


# ---- portals: compiling -------------------------------------------------

# `source` of [portals] in the repository that has the shared portals itself. A lock file cannot
# name the commit that it is in, so there is no commit, and no copy of the portals.
HERE = "here"
PORTALS_NOTE = """\
<!-- Written by `helen.py portals sync`: do not edit this file. Each portal names the file that
its text comes from. The files in {local} are this repository's, so edit
those. The ones in {shared} are helen's: to say something else here, write
{local}/<name of the portal or rule>.md. Then run `helen.py portals sync`. -->
"""
NOTE_HERE = """\
<!-- Written by `helen.py portals sync`: do not edit this file. Each portal names the file that
its text comes from. The ones in {local} are only for this repository. The ones
in {shared} are for each repository that uses them: to say something else only here, write
{local}/<name of the portal or rule>.md. Then run `helen.py portals sync`. -->
"""
SKILL_NOTE = """
<!-- Written by `helen.py portals sync` from {source}
and {local}.
Do not edit this file: edit the second one, and run `helen.py portals sync`. -->"""
SKILL_STEP = """\
Find the top directory of the target repository with `git rev-parse --show-toplevel`, run in
the repository that you are changing. It can differ from the one that this file is in.

- **It is `{repository}`:** follow the text from the heading "{title}" to the end of this file,
  where it differs from the rest.
- **It is another repository:** ignore everything from that heading to the end of this file, also
  what is under other headings. Read whichever of these exists, and follow it where it differs
  from this file:
  - `<top>/.helen/skills/extensions/{name}.md`
  - `<top>/.agents/.helen/skills/extensions/{name}.md`

  If neither exists, use the defaults in this file, and say so."""
CHANGES = {"drop": list, "after": dict}
# The share of words in the same order from which a new rule can be an old one, reworded.
SAME_RULE = 0.7


def readable_portals(text, shown):
    try:
        return portals_in(text)
    except PortalError as error:
        sys.exit(f"{shown}: {error}")


def read_portals(folder):
    """{name: text} of the portal files in a folder."""
    found = {}
    for path in listed_files(folder) if folder.is_dir() else ():
        if path.suffix != ".md" or not PORTAL_NAME.fullmatch(path.stem):
            sys.exit(f"{path} is not a portal: its name has to be <portal>.md or "
                     "<portal>.<rule>.md")
        found[path.stem] = path.read_text()
    return found


def renamed(shared, old_shared, known, gone):
    """What to say about a rule `gone` that helen does not have: (the rule that has its
    text now, True), or (the closest rule that is new, False), or (None, False). `old_shared`
    has the portals as they were at the last sync, and `known` the rules of the lock file."""
    portal = gone.partition(".")[0]
    rules, before = {}, set()
    for texts, found in ((shared, rules), (old_shared, None)):
        for name, text in texts.items():
            for rule, place in readable_portals(text, f"helen's portal {name}").items():
                if found is not None:
                    found[rule] = text_in(text, place)
                else:
                    before.add(rule)
    old = None
    if portal in old_shared:
        place = portals_in(old_shared[portal]).get(gone)
        old = text_in(old_shared[portal], place) if place else None
    digests = {known[gone]["helen"]} if gone in known else set()
    if old is not None:
        digests |= {meaning_digest(old), text_digest(old)}
    for rule, text in rules.items():
        if {meaning_digest(text), text_digest(text)} & digests:
            return rule, True
    if old is None:
        return None, False
    words = " ".join(paragraph_texts(old)).split()
    # Only a rule that was not there: another one has its own text to keep.
    close = [(difflib.SequenceMatcher(None, words, " ".join(paragraph_texts(text)).split(),
                                      autojunk=False).ratio(), rule)
             for rule, text in rules.items() if rule not in before]
    ratio, rule = max(close, default=(0, None))
    return (rule, False) if ratio >= SAME_RULE else (None, False)


class Portals:
    """The portals of one repository, and the file that they make. `shared` has helen's
    texts as they are in helen, and `local` the repository's own. A local portal with the
    name of a shared portal or rule replaces it."""

    def __init__(self, managed, shared, local, old_shared=None, steps=None):
        self.managed, self.names, self.local = managed, managed.names, local
        self.old_shared = old_shared or {}
        # {<skill>.step-<number>: the text here}
        self.steps = steps if steps is not None else managed.step_files()
        # {name of a rule: its name at the last sync}
        self.moved = {}
        self.bases_read = {}
        self.shared = {name: shared[name] for name in managed.names if name in shared}
        self.changes, self.rendered = {}, {}
        # {name of a portal: (owner/name, ref)} of those that do not come from `source`.
        self.origins = managed.origins
        for name in self.names:
            given = dict(managed.settings.get(name, {}))
            given.pop("source", None)
            given.pop("ref", None)
            changes = {key: given.pop(key, kind()) for key, kind in CHANGES.items()}
            self.changes[name] = self.checked_changes(name, changes)
            if name in self.shared:
                self.rendered[name], _ = render(f"portals.{name}", self.shared[name], given)
            elif given or any(changes.values()):
                sys.exit(f"[portals.{name}] is for a portal that helen does not have")
        self.check_names()

    def step(self, name):
        """The match of STEP_NAME for a changed step of a skill, or None for a rule."""
        match = STEP_NAME.fullmatch(name)
        return match if match and match["skill"] in self.managed.step_changes else None

    def base_of(self, name):
        """helen's text of a replaced or dropped rule, as it was when this repository last
        had no open finding about it, or None."""
        name = self.moved.get(name, name)
        if name not in self.bases_read:
            self.bases_read[name] = self.read_base(name)
        return self.bases_read[name]

    def read_base(self, name):
        path = self.managed.folder("base") / f"{name}.md"
        known = self.managed.lock.get("files", {}).get(self.path_of("base", name))
        # A file that somebody edited is not what helen's text was.
        return path.read_text() if path.is_file() and digest(path) == known else None

    def new_bases(self, rules):
        """{path from the top: text} of the bases that the lock file's `rules` need."""
        found = {}
        for name, rule in rules.items():
            # While a finding is open, the base stays what both texts changed from.
            text = self.base_of(name) if rule["open"] else \
                self.helen_text(name, rendered=True) + "\n"
            if text is not None:
                found[self.path_of("base", name)] = text
        return found

    def path_of(self, kind, name):
        """`portals/local/<name>.md` in the config folder, from the top. The shared portals of
        this repository itself are in `managed-files/portals/`."""
        if kind == "local" and (step := self.step(name)):
            folder = self.managed.target.folder.relative_to(self.managed.target.top)
            return f"{folder}/portals/skill-steps/{step['skill']}/{step['number']}.md"
        if kind == "shared" and self.managed.source == HERE and name not in self.origins:
            top = self.managed.target.top
            return f"{shared_folder(top, 'portals')}/{name}.md"
        folder = self.managed.target.folder.relative_to(self.managed.target.top)
        return f"{folder}/portals/{kind}/{name}.md"

    @staticmethod
    def checked_changes(name, changes):
        lists = [changes["drop"], *(changes["after"].values()
                                    if isinstance(changes["after"], dict) else [None])]
        if not all(isinstance(entry, list) and all(isinstance(item, str) for item in entry)
                   for entry in lists):
            sys.exit(f"[portals.{name}] takes drop = [\"rule\"] and "
                     "after = { rule = [\"local portal\"] }")
        return changes

    def rules(self, name):
        """[name of the portal, a dot, and name of the rule] in a shared portal."""
        return list(readable_portals(self.shared[name], f"helen's portal {name}"))

    def check_names(self):
        """Refuse a name that leads to nothing, because its text would be left out."""
        used, known = set(), set(self.shared)
        for name in self.names:
            if name not in self.shared and name not in self.local:
                sys.exit(f"there is no portal named {name}: helen has none, and there is no "
                         f"{self.path_of('local', name)}")
            rules = self.rules(name) if name in self.shared else []
            known |= set(rules)
            drop, after = self.changes[name]["drop"], self.changes[name]["after"]
            for rule in [*drop, *after]:
                if f"{name}.{rule}" not in rules:
                    sys.exit(f"[portals.{name}]: helen's portal has no rule {rule}. It has "
                             + ", ".join(rule.partition(".")[2] for rule in rules)
                             + self.renamed_note(f"{name}.{rule}"))
            for rule in drop:
                if f"{name}.{rule}" in self.local:
                    sys.exit(f"[portals.{name}] drops {rule}, and "
                             f"{self.path_of('local', f'{name}.{rule}')} replaces it")
            added = [item for items in after.values() for item in items]
            for item in added:
                if item not in self.local:
                    sys.exit(f"[portals.{name}] adds {item}, and there is no "
                             + self.path_of("local", item))
            replaced = {rule for rule in rules if rule in self.local}
            if name in self.local and name in self.shared and (replaced or drop or after):
                sys.exit(f"{self.path_of('local', name)} replaces the whole portal, so it "
                         "cannot have changes to its rules too")
            used |= {name, *added, *replaced}
        # With an empty list, helen writes nothing, and the local portals do no harm.
        for name in sorted(set(self.local) - used) if self.names else ():
            sys.exit(f"{self.path_of('local', name)} is in no file: list {name} in "
                     "`agents` or in `after`, or delete it"
                     + (". helen has no such rule in a portal that is listed"
                        + self.renamed_note(name)
                        if "." in name and name not in known else ""))

    def renamed_note(self, gone):
        """How to repair a name of a rule that helen renamed, or ""."""
        new, same = renamed(self.shared, self.old_shared,
                            self.managed.lock.get("rules", {}), gone)
        if not new:
            return ""
        if not same:
            return f". Its new name can be {new}, whose text is close to the old one"
        portal, _, rule = gone.partition(".")
        new_portal, _, new_rule = new.partition(".")
        steps = []
        if gone in self.local:
            steps.append(f"rename {self.path_of('local', gone)} to "
                         f"{self.path_of('local', new)}")
        given = self.changes.get(portal, {})
        if rule in given.get("drop", []) or rule in given.get("after", {}):
            steps.append(f"write {new_rule} in place of {rule} in [portals.{portal}]"
                         if portal == new_portal else
                         f"move {rule} from [portals.{portal}] to [portals.{new_portal}], "
                         f"as {new_rule}")
        return f". helen renamed it to {new}" + (": " + ", and ".join(steps) if steps else "")

    def giver(self, name):
        """Who a shared portal or rule is from, in words: "helen", or "owner/name"."""
        origin = self.origins.get(name.partition(".")[0])
        return origin[0] if origin else "helen"

    def helen_text(self, name, rendered=False):
        """helen's text of a portal, a rule or a step, as it is there or with the settings."""
        if step := self.step(name):
            return self.managed.helen_step(step["skill"], step["number"])
        portal = name if name in self.shared else name.partition(".")[0]
        text = (self.rendered if rendered else self.shared)[portal]
        if portal != name:
            return text_in(text, portals_in(text)[name])
        # A copy of the whole portal does not have the markers of the rules.
        return without_markers(text) if rendered else text

    def overrides(self):
        """{portal or rule of helen's: the text here, or None when it is dropped}"""
        found = {}
        for name in self.shared:
            for entry in [name, *self.rules(name)]:
                if entry in self.local:
                    found[entry] = self.local[entry]
            found.update((f"{name}.{rule}", None) for rule in self.changes[name]["drop"])
        found.update(self.steps)
        for skill, changes in self.managed.step_changes.items():
            found.update((f"{skill}.step-{number}", None) for number in changes["drop"])
        return found

    def marked(self, name, kind, lines, space=()):
        return [f'<!-- block:{name} source="{self.path_of(kind, name)}" -->', *space,
                *lines, *space, f"<!-- /block:{name} -->"]

    def shared_lines(self, name):
        """helen's portal with the changes to its rules. The markers of an unchanged rule
        are left out, because an agent reads this text in each session."""
        text, changes, out = self.rendered[name], self.changes[name], []
        lines, position = lines_of(text), 0
        inside = [portal for portal in portals_in(text).values() if portal.parent is None]
        for portal in sorted(inside, key=lambda portal: portal.first):
            rule = portal.name.removeprefix(f"{name}.")
            out += lines[position:portal.first - 2]
            position = portal.last + 1
            if portal.name in self.local:
                out += self.marked(portal.name, "local", bare(self.local[portal.name]))
            elif rule not in changes["drop"]:
                out += lines[portal.first - 1:portal.last]
            elif out and not out[-1] and lines[position:position + 1] == [""]:
                position += 1
            for added in changes["after"].get(rule, []):
                out += self.marked(added, "local", bare(self.local[added]))
        return bare("\n".join(out + lines[position:]))

    def compiled(self):
        parts = [self.marked(name, "local", bare(self.local[name]), [""])
                 if name in self.local else
                 self.marked(name, "shared", self.shared_lines(name), [""])
                 for name in self.names]
        folders = {kind: str(Path(self.path_of(kind, "x")).parent)
                   for kind in ("local", "shared")}
        note = NOTE_HERE if self.managed.source == HERE else PORTALS_NOTE
        text = note.format(**folders) + "\n" + "\n\n".join(
            "\n".join(part) for part in parts) + "\n"
        readable_portals(text, "the compiled file")
        return text


# A step is an item of a numbered list at the start of a line. A changed one has the name
# <skill>.step-<number>, and is merged as a rule of a portal is.
STEP_ITEM = re.compile(r"(\d+)\.[ \t]+(?=\S)")
# A step is named by its number, such as 4. When two lists of a skill have that number, by the
# list and the number, such as 2-4.
STEP_ID = r"(?:[1-9]\d*-)?[1-9]\d*"
STEP_NAME = re.compile(rf"(?P<skill>.+)\.step-(?P<number>{STEP_ID})$")
CHANGED_NOTE = """
<!-- Written by `helen.py portals sync` from {source},
[portals.skill-steps] in config.toml{and_files}.
Do not edit this file: edit those, and run `helen.py portals sync`. -->"""
STEPS_NOTE = """
**The steps of this copy are those of `{repository}`.** When you change another repository,
read `{remote}` of `{repository}` in place of this file."""


def fence_at(line):
    """FENCE, also behind the markers of list items, as in `1. ```sh`."""
    return FENCE.match(re.sub(r"\A[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+)*", "", line))


def numbered_steps(text):
    """{number: [(first line, last line, width of the marker)]} of each step, with lines
    counted from 0. A step goes on through indented lines, and those of its blocks of code."""
    lines, found, fence, number = lines_of(text), {}, "", 0
    while number < len(lines):
        line = lines[number]
        item = None if fence else STEP_ITEM.match(line)
        opened = None if item else fence_at(line)
        if fence:
            if re.fullmatch(rf"[ \t]*{re.escape(fence[0])}{{{len(fence)},}}[ \t]*", line):
                fence = ""
        elif opened:
            fence = opened[1]
        elif item:
            opened = fence_at(line)
            last, blank, after = number, False, number + 1
            inner = opened[1] if opened else ""
            while after < len(lines):
                here = lines[after]
                if inner:
                    if re.fullmatch(rf"[ \t]*{re.escape(inner[0])}{{{len(inner)},}}[ \t]*",
                                    here):
                        inner = ""
                elif not here.strip():
                    blank = True
                    after += 1
                    continue
                elif here[0] in " \t":
                    start = fence_at(here)
                    inner = start[1] if start else ""
                elif blank or re.match(r"\d+\.\s|[-*+]\s|#|>|\||<!--|`{3}|~{3}|(-{3,}|\*{3,}|_{3,})\s*$",
                                       here):
                    break
                last, blank, after = after, False, after + 1
            found.setdefault(int(item[1]), []).append((number, last, len(item[0])))
            number = last
        number += 1
    return found


def step_ids(text):
    """{the name of a step: (first line, last line, width of the marker)}, in the order of the
    text. A list begins at a number that is not over the one before it."""
    places = sorted((place, number) for number, found in numbered_steps(text).items()
                    for place in found)
    times = collections.Counter(number for _, number in places)
    found, listed, before = {}, 0, None
    for place, number in places:
        if before is None or number <= before:
            listed += 1
        before = number
        found[str(number) if times[number] == 1 else f"{listed}-{number}"] = place
    return found


def step_order(name):
    return [int(part) for part in name.split("-")]


def step_words(name):
    """"step 4", or "step 4 of list 2"."""
    listed, dash, number = name.rpartition("-")
    return f"step {number}" + (f" of list {listed}" if dash else "")


def step_of(text, shown, name):
    """(first line, last line, width, text without the number) of one step."""
    places = step_ids(text)
    if name not in places:
        number = name.rpartition("-")[2]
        others = [other for other in places if other.rpartition("-")[2] == number]
        sys.exit(f"{shown} has no step {name}, so it cannot be changed"
                 + (f". Name it {' or '.join(others)}" if others else ""))
    first, last, width = places[name]
    lines = lines_of(text)[first:last + 1]
    body = [lines[0][width:]] + [line[min(width, len(line) - len(line.lstrip(" "))):]
                                 for line in lines[1:]]
    return first, last, width, "\n".join(body) + "\n"


def step_title(text):
    """What a step is called, by which it is found again when helen rewords it: the bold text
    that it starts with, else its first six words."""
    lead = re.match(r"\s*\*\*.+?\*\*", text, re.DOTALL)
    return " ".join(lead[0].split() if lead else text.split()[:6])


def indented(lines, width):
    return [" " * width + line if line else "" for line in lines]


def compiled_skill(target, name, repository, layers=(), steps=None):
    """The text of a shared skill with the extension of this repository at its end, and with
    its changes to the steps. `layers` has the files of skills/extensions/ to put there, in
    order, in place of <name>.md. `steps` is (drop, after, replaced): the numbers to leave
    out, {number: [(name, path, text)]} to add, and {number: (path, text)} to replace."""
    drop, after, replaced = steps or ((), {}, {})
    changed = bool(drop or after or replaced)
    shown = f"helen's skill {name}"
    source = target.remote / name / "SKILL.md"
    paths = [target.folder / "skills" / "extensions" / layer for layer in layers] \
        or [extension_of(target, name)]
    # A layer can be missing, such as one of an organization that not each repository has.
    present = [path for path in paths if path.is_file()]
    if not source.is_file():
        sys.exit(f"[portals] skills: {name} is not in {target.remote}. List it in `skills` at "
                 "the top of config.toml, and run sync")
    text = source.read_text()
    # `sync` says that the list does not need the name.
    if not present and not changed:
        return text
    step = readable_portals(text, shown).get(f"{name}.extension")
    if present and not step:
        sys.exit(f"{shown} does not mark the step that reads the extension, so it cannot be "
                 "compiled yet")
    lines, stamp = lines_of(text), STAMP.search(text)
    end = text[:stamp.start()].count("\n") if stamp else len(lines)
    front = lines.index("---", 1) + 1
    title = f"Additions of `{repository}`"
    names = [str(path.relative_to(target.top)) for path in present]
    blocks, markers = [], []
    for number, path in enumerate(present, 1):
        marker = f"{name}.here" + (f"-{number}" if number > 1 else "")
        markers.append(marker)
        blocks.append([f'<!-- block:{marker} source="{names[number - 1]}" -->', "",
                       *([f"## {title}", ""] if number == 1 else []),
                       *moved_text(path.read_text(), path.parent, target.compiled / name), "",
                       f"<!-- /block:{marker} -->", ""])
    files = [*names, *(path for path, _ in replaced.values()),
             *(path for added in after.values() for _, path, _ in added)]
    where = " and ".join(files)
    if changed:
        note = CHANGED_NOTE.format(source=source.relative_to(target.top),
                                   and_files=f" and {where}" if files else "").split("\n")
        note += STEPS_NOTE.format(repository=repository,
                                  remote=source.relative_to(target.top)).split("\n")
        if drop:
            left = ", ".join(step_words(name) for name in sorted(set(drop), key=step_order))
            note += [f"Left out here: {left}. Skip each reference to a step that is left out."]
    else:
        note = SKILL_NOTE.format(source=source.relative_to(target.top),
                                 local=where).split("\n")
    # [(first line to replace, the line after the last one, the new lines)]
    edits = [(front, front, note)]
    if present:
        edits += [(step.first - 2, step.last + 1,
                   SKILL_STEP.format(repository=repository, title=title, name=name)
                   .split("\n")),
                  (end, end, [line for block in blocks for line in block])]

    def moved(path, words, width):
        body = moved_text(words, (target.top / path).parent, target.compiled / name,
                          whole=False)
        marker = " " * width
        return body, marker

    for number in sorted({*drop, *after, *replaced}, key=step_order):
        first, last, width, old = step_of(text, shown, number)
        plain = number.rpartition("-")[2]
        new = lines[first:last + 1]
        if number in drop:
            new = []
        elif number in replaced:
            path, words = replaced[number]
            portal = f"{name}.step-{number}"
            markers.append(portal)
            body, _ = moved(path, re.sub(rf"\A{plain}\.[ \t]+", "", words), width)
            new = [f'<!-- block:{portal} source="{path}" -->',
                   f"{plain}. {body[0] if body else ''}", *indented(body[1:], width),
                   f"<!-- /block:{portal} -->"]
        for added, path, words in after.get(number, []):
            portal = f"{name}.{added}"
            markers.append(portal)
            body, margin = moved(path, words, width)
            new += ["", f'{margin}<!-- block:{portal} source="{path}" -->',
                    *indented(body, width), f"{margin}<!-- /block:{portal} -->"]
        stop = last + 1
        if not new and lines[first - 1:first] == [""] and lines[stop:stop + 1] == [""]:
            stop += 1
        edits.append((first, stop, new))
    out, position = [], 0
    for first, stop, new in sorted(edits, key=lambda edit: (edit[0], edit[1])):
        if first < position:
            sys.exit(f"{shown}: a changed step holds the step that reads the extension")
        out += lines[position:first] + new
        position = stop
    text = "\n".join(out + lines[position:]) + "\n"
    # An open block of code, or a marker, in the extension would take in the end of the skill.
    # The specification of text portals does not count a fence that opens after a list marker,
    # so each program that reads the markers would take its end for the start of a block.
    try:
        found = portals_in(text)
    except PortalError:
        found = {}
    if not set(markers) <= set(found):
        if any(fence_at(line) and not FENCE.match(line.lstrip(" \t"))
               for line in lines_of(source.read_text())):
            sys.exit(f"{shown} opens a block of code after a list marker, so the portals of a "
                     "compiled copy cannot be read. It cannot be compiled")
        sys.exit(f"{where} cannot be compiled, because the end of the skill would be inside its "
                 "text. Close each block of code, open it on a line of its own and not after a "
                 "list marker, and take out markers of portals")
    return text


def extension_of(target, name):
    return target.folder / "skills" / "extensions" / f"{name}.md"


def moved_text(text, old, new, whole=True):
    """The lines of a file with its relative links changed for another folder. With `whole`,
    for the end of a skill: without its title, and each heading one level lower."""
    lines, fenced, title = [], fence_lines(text), whole

    def moved(before, path, after):
        if re.match(r"[A-Za-z][A-Za-z0-9+.-]*:|[#/]", path):
            return before + path + after
        path, mark, part = path.partition("#")
        return before + os.path.relpath(old / path, new) + mark + part + after

    def link(match):
        return moved(*match.groups())

    def with_links(part):
        # `](path)`, also with a title, and `](<my path>)`.
        part = re.sub(r"(\]\([ \t]*)([^)<\s]+)((?:\s+[\"'(][^)]*)?\s*\))", link, part)
        return re.sub(r"(\]\([ \t]*<)([^>\n]+)(>)", link, part)
    for number, line in enumerate(bare(text), 1):
        if number not in fenced:
            if line.startswith("# ") and title:
                title = False
                continue
            if whole:
                line = re.sub(r"^(#{1,5}) ", r"#\1 ", line)
            # `[label]: path` is the whole line, apart from a title. `[^1]: ` is a footnote.
            defined = re.fullmatch(r"( {0,3}\[(?!\^)[^\]]+\]:[ \t]*)(?:([^<\s]+)|<([^>]+)>)"
                                   r"([ \t]+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?", line)
            if defined:
                line = moved(defined[1] + ("<" if defined[3] else ""), defined[2] or defined[3],
                             (">" if defined[3] else "") + (defined[4] or ""))
            else:
                line = with_code(line, with_links)
        title = title and not line
        lines.append(line)
    return bare("\n".join(lines))


def with_code(line, change):
    """A line with `change` applied to what is outside of its inline code."""
    out, position = "", 0
    for code in re.finditer(r"(`+)(?!`).*?(?<!`)\1(?!`)", line):
        out += change(line[position:code.start()]) + code[0]
        position = code.end()
    return out + change(line[position:])


def fence_lines(text):
    """The numbers of the lines in blocks of code, also in a list or a quote, for the text
    without blank lines at its edges."""
    found, fence, quoted, most = set(), "", False, 3
    for number, whole in enumerate(bare(text), 1):
        before = re.match(r"(?:[ \t>]|[-*+] |\d+[.)] )*", whole)[0]
        if quoted and ">" not in before:
            # A block of code ends with its quote, also without a closing fence.
            fence = ""
        inside = whole[before.rfind(">") + 1:] if quoted else whole
        if fence:
            found.add(number)
            if re.fullmatch(rf"[ \t]{{0,{most}}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*",
                            inside):
                fence = ""
        elif opened := FENCE.match(whole[len(before):]):
            fence, quoted = opened[1], ">" in before
            # The end of the block has at most 3 spaces more than the text around the block.
            around = len(before) - before.rfind(">") - 1
            most = around + 3 if around > 3 or before.strip(" \t>") else 4 if quoted else 3
            found.add(number)
    return found


def repository_name(target):
    """`owner/name` of origin, or the name of the folder of the main worktree. The lock file
    keeps it, because a fork can have another one. `portals sync --force` reads it again."""
    url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=target.top,
                         capture_output=True, text=True).stdout.strip()
    # Not a path on this computer, which says nothing to somebody else.
    found = re.search(r"^(?:\w+://[^/]+/|[\w.-]+@[\w.-]+:)(?:.*/)?([\w.-]+/[\w.-]+?)(?:\.git)?/?$",
                      url)
    folder = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir",
                      cwd=target.top))
    return found[1] if found else (folder.parent if folder.name == ".git" else folder).name


def agents_file(top):
    """The path of the file to write, from the top. Agents read AGENTS.md or CLAUDE.md."""
    agents, claude = top / "AGENTS.md", top / "CLAUDE.md"
    if (claude.exists() or claude.is_symlink()) \
            and os.path.realpath(claude) != os.path.realpath(agents):
        sys.exit("CLAUDE.md is not the same file as AGENTS.md, so an agent could read text "
                 "that helen did not write. Put its text in AGENTS.md, and make CLAUDE.md a "
                 "link: ln -s AGENTS.md CLAUDE.md")
    place = Path(os.path.realpath(agents))
    if not place.is_relative_to(os.path.realpath(top)):
        sys.exit("AGENTS.md is a link to a file outside the repository")
    return str(place.relative_to(os.path.realpath(top)))


def can_run(path):
    return bool(path.stat().st_mode & 0o100)


class ManagedPortals(Managed):
    """[portals], whose files are helen's copies of the shared portals and AGENTS.md."""

    def __init__(self, target, kind):
        super().__init__(target, kind)
        if self.lock.get("format", PORTALS) > PORTALS:
            sys.exit(f"{self.lock_file} is from a newer helen, whose format of portals this "
                     "one does not know. Run sync --update")

    def read(self):
        super().read()
        if self.source not in ("helen", HERE):
            sys.exit(f"[portals] source is \"helen\" or \"{HERE}\", and not {self.source!r}")
        # As a table, `skills` has the settings of a portal with that name.
        skills = self.table.get("skills", [])
        self.skills = skills if isinstance(skills, list) else []
        for name in self.skills:
            if name not in self.target.skills:
                sys.exit(f"[portals] skills: {name} is not in `skills` at the top of config.toml")
        self.origins = self.read_origins()
        self.step_changes, self.titles = self.read_steps(), {}
        layers = self.table.get("extensions", {})
        self.extensions = layers if "extensions" not in self.settings else {}
        for name, files in self.extensions.items():
            if name not in self.skills:
                sys.exit(f"[portals] extensions: {name} is not in `skills` of [portals]")
            if not isinstance(files, list) or not files or not all(
                    isinstance(file, str) and re.fullmatch(r"\w[\w.-]*\.md", file)
                    for file in files) or len(set(files)) != len(files):
                sys.exit(f"[portals] extensions: {name} takes a list of names of files in "
                         "skills/extensions/, each once, such as [\"org.md\", "
                         f"\"{name}.md\"]")
        self.repository = self.lock.get("repository") or repository_name(self.target)

    def read_steps(self):
        """{skill: {"drop": [number], "after": {number: [name]}}} for each skill whose steps
        this repository changes, from [portals.skill-steps] and the folder of that name."""
        table = self.table.get("skill-steps", {})
        folder = self.target.folder / "portals" / "skill-steps"
        files = {path.name: sorted(file.name for file in path.iterdir() if file.name != CACHE)
                 for path in sorted(folder.glob("*")) if path.is_dir()}
        found = {}
        for skill in sorted({*table, *files}):
            shown = f"[portals.skill-steps.{skill}]"
            if skill not in self.skills:
                sys.exit(f"{shown} or portals/skill-steps/{skill}/: {skill} is not in "
                         "`skills` of [portals]")
            if skill in self.names:
                sys.exit(f"{shown}: a portal has the name {skill} too")
            given = table.get(skill, {})
            takes = (f"{shown} takes drop = [6] and after = {{ 2 = [\"name\"] }}, with numbers "
                     "of steps, or \"2-6\" for step 6 of list 2. A name is not a number, is not two "
                     "numbers such as 2-6, and does not start with step-")
            if not isinstance(given, dict) or set(given) - {"drop", "after"}:
                sys.exit(takes)
            drop, after = given.get("drop", []), given.get("after", {})
            if not isinstance(drop, list) or not isinstance(after, dict) \
                    or not all(type(number) in (int, str)
                               and re.fullmatch(STEP_ID, str(number), re.ASCII)
                               for number in drop) \
                    or not all(re.fullmatch(STEP_ID, key, re.ASCII) and isinstance(names, list)
                               and all(isinstance(item, str) and SKILL_NAME.fullmatch(item)
                                       and item not in ("here", "extension")
                                       and not re.fullmatch(STEP_ID, item) and not item.isdigit()
                                       and not item.startswith("step-")
                                       for item in names)
                               for key, names in after.items()):
                sys.exit(takes)
            drop = [str(number) for number in drop]
            for key in after:
                if key in drop:
                    sys.exit(f"{shown} drops {key} and adds to it: replace the step with "
                             f"portals/skill-steps/{skill}/{key}.md instead")
            added = [item for names in after.values() for item in names]
            for item in added:
                if f"{item}.md" not in files.get(skill, []):
                    sys.exit(f"{shown} adds {item}, and there is no portals/skill-steps/"
                             f"{skill}/{item}.md")
            for file in files.get(skill, []):
                number = re.fullmatch(rf"({STEP_ID})\.md", file)
                if number and number[1] in drop:
                    sys.exit(f"{shown} drops {number[1]}, and portals/skill-steps/{skill}/"
                             f"{file} replaces it")
                if not number and file.removesuffix(".md") not in added:
                    sys.exit(f"portals/skill-steps/{skill}/{file} is not used: name it "
                             "<number of a step>.md, or list it in `after`")
            if len(set(added)) != len(added):
                sys.exit(f"{shown} adds a text twice")
            found[skill] = {"drop": sorted(set(drop), key=step_order), "after": after}
        return found

    def adds_to(self, skill):
        """Whether the repository has anything to compile into a skill."""
        layers = [self.target.folder / "skills" / "extensions" / name
                  for name in self.extensions.get(skill, [f"{skill}.md"])]
        changes = self.step_changes.get(skill, {})
        return any(path.is_file() for path in layers) or bool(
            changes.get("drop") or changes.get("after")
            or any(name.startswith(f"{skill}.step-") for name in self.step_files()))

    def step_file(self, skill, name):
        return self.target.folder / "portals" / "skill-steps" / skill / f"{name}.md"

    def step_files(self):
        """{<skill>.step-<number>: the text of the file that replaces it}"""
        found = {}
        for skill in self.step_changes:
            for path in sorted((self.step_file(skill, "x").parent).glob("*.md")):
                if not re.fullmatch(STEP_ID, path.stem, re.ASCII):
                    continue
                text = path.read_text()
                # A file that starts with its number is read as the step without it.
                numbered = re.match(r"\d+\.[ \t]+", text)
                if numbered and not re.search(r"(?m)^\d+\.\s", text[numbered.end():]):
                    lines, width = lines_of(text[numbered.end():]), numbered.end()
                    text = "\n".join([lines[0]] + [
                        line[min(width, len(line) - len(line.lstrip(" "))):]
                        for line in lines[1:]]) + "\n"
                found[f"{skill}.step-{path.stem}"] = text
        return found

    def helen_skill(self, skill):
        path = self.target.remote / skill / "SKILL.md"
        if not path.is_file():
            sys.exit(f"[portals] skills: {skill} is not in {self.target.remote}. Run sync")
        return path.read_text()

    def helen_step(self, skill, number):
        return step_of(self.helen_skill(skill), f"helen's skill {skill}", number)[3]

    def helen_steps(self, skill):
        """{name of a step: [hash, title]} of each step of the skill."""
        text = self.helen_skill(skill)
        found = {}
        for number in step_ids(text):
            words = step_of(text, f"helen's skill {skill}", number)[3]
            found[number] = [meaning_digest(words), step_title(words)]
        return found

    def moves_of(self, skill):
        """Where each step that the skill had at the last sync is now: {number then: number
        now, or None}. It looks only at helen's skill, never at the files of the repository."""
        steps = self.helen_steps(skill)
        before = {number: step for number, step
                  in self.lock.get("skill-steps", {}).get(skill, {}).items()
                  if re.fullmatch(STEP_ID, number)}
        if before == {number: steps.get(number) for number in before}:
            return {number: number for number in before}
        def places_of(found_in, text):
            return {number for number, step in found_in.items() if step[0] == text}

        # A step stays when its text is at the same numbers as before.
        found = {number: number for number, step in before.items()
                 if places_of(before, step[0]) == places_of(steps, step[0])}
        # By its text, and by its title when helen has reworded it. Only a text or a title
        # that one step had and one step has says which step it was, among the steps that
        # are not matched yet. A lock file from before helen named the steps of lists has
        # only the numbers that one list had, so those are looked at first.
        pools = [steps]
        if not any("-" in number for number in before):
            pools.insert(0, {number: step for number, step in steps.items()
                             if "-" not in number})
        for part in (0, 1):
            for pool in pools:
                then = collections.Counter(step[part] for number, step in before.items()
                                           if number not in found)
                now = {}
                for place, there in pool.items():
                    if place not in found.values():
                        now.setdefault(there[part], []).append(place)
                for number, step in before.items():
                    if number not in found and then[step[part]] == 1 \
                            and len(now.get(step[part], [])) == 1:
                        found[number] = now[step[part]][0]
        return {number: found.get(number) for number in before}

    def moved_since(self, replaced, rules=()):
        """A message for each skill or set of rules where a number or a name that the
        repository uses meant another text at the last sync. `rules` has a line for each such
        name. All are named at once, because --renamed confirms all of them."""
        found = [why for why in (self.moved_numbers(skill, replaced)
                                 for skill in self.step_changes) if why]
        if rules:
            found.insert(0, "helen moved rules to other names:\n  " + "\n  ".join(rules))
        return found

    def refuse_moved(self, found, update):
        sys.exit("\n".join(found) + "\nUse the names and numbers that have your texts now, "
                 "and delete what was for a removed one. Then run portals sync "
                 + ("--update " if update else "") + "--renamed, also when yours are already "
                 "right")

    def moved_numbers(self, skill, replaced):
        """The numbers of one skill that had another step at the last sync, as a message, or
        "". No program can tell whether somebody wrote a number before or after that."""
        moves, changes = self.moves_of(skill), self.step_changes[skill]
        used = [
            *((match["number"], f"{match['number']}.md") for name in replaced
              if (match := STEP_NAME.fullmatch(name)) and match["skill"] == skill),
            *((number, f"drop of {number}") for number in changes["drop"]),
            *((number, f"{added}.md after {number}")
              for number, names in changes["after"].items() for added in names)]
        why = []
        for number, what in sorted(used, key=lambda one: (step_order(one[0]), one[1])):
            if moves.get(number, number) == number:
                continue
            title = self.lock["skill-steps"][skill][number][1]
            then = (f"is now step {moves[number]}" if moves[number] else
                    "is gone, or has another title")
            why.append(f"{what}: at the last sync step {number} was `{title}`, which {then}")
        if not why:
            return ""
        folder = self.step_file(skill, "x").parent.relative_to(self.target.top)
        return (f"the steps of {skill} changed in helen, for {folder} and "
                f"[portals.skill-steps.{skill}]:\n  " + "\n  ".join(why))

    def steps_of_skill(self, skill, replaced):
        """What `compiled_skill` takes as `steps`, and the steps for the lock file."""
        changes = self.step_changes.get(skill)
        if not changes:
            return None, {}

        def here(name):
            return str(self.step_file(skill, name).relative_to(self.target.top))

        numbers = {match["number"]: text for name, text in replaced.items()
                   if (match := STEP_NAME.fullmatch(name)) and match["skill"] == skill}
        after = {number: [(name, here(name), self.step_file(skill, name).read_text())
                          for name in names] for number, names in changes["after"].items()}
        records = self.helen_steps(skill)
        return (changes["drop"], after,
                {number: (here(number), words) for number, words in numbers.items()}), records

    def read_origins(self):
        """{portal: (owner/name, ref)} from `source` and `ref` in the table of a portal."""
        found = {}
        for name in self.names:
            given = self.settings.get(name, {})
            source, ref = given.get("source"), given.get("ref", "main")
            if source is None:
                if "ref" in given:
                    sys.exit(f"[portals.{name}] has a `ref` without a `source`")
                continue
            if not isinstance(source, str) or not isinstance(ref, str) or ref.startswith("-") \
                    or not REPOSITORY.fullmatch(source):
                sys.exit(f"[portals.{name}] takes source = \"owner/name\" and a `ref`")
            if source.split("/")[0].lower() != self.owner() and source not in self.trusted:
                sys.exit(f"{source} belongs to another owner, who could change what an agent "
                         "reads here. Read what you would take from it, and then add it to "
                         "`trusted` in [portals]")
            found[name] = source, ref
        return found

    def locked_origin(self, name):
        """What the lock file has about the source of a portal, if it is still the same."""
        known = self.lock.get("sources", {}).get(name, {})
        same = (known.get("source"), known.get("ref")) == self.origins[name]
        return known if same else {}

    def source_of(self, shown):
        """The file in skills/remote/ from which sync makes this file of a compiled skill."""
        return self.target.remote / (self.target.top / shown).relative_to(self.target.compiled)

    def skill_files(self, replaced=None):
        """{path from the top: bytes} of the compiled skills, from what is in the repository.
        `replaced` has the texts of changed steps after a merge, whose numbers the caller has
        checked."""
        check = replaced is None
        replaced = self.step_files() if check else replaced
        if check:
            if found := self.moved_since(replaced):
                self.refuse_moved(found, False)
        found, self.titles = {}, {}
        for name in self.skills:
            for path in sorted((self.target.remote / name).rglob("*")):
                if path.is_file() and CACHE not in path.parts:
                    place = self.target.compiled / name / path.relative_to(
                        self.target.remote / name)
                    found[str(place.relative_to(self.target.top))] = path.read_bytes()
            steps, titles = self.steps_of_skill(name, replaced)
            if titles:
                self.titles[name] = titles
            text = compiled_skill(self.target, name, self.repository,
                                  self.extensions.get(name, ()), steps)
            found[str((self.target.compiled / name / "SKILL.md").relative_to(
                self.target.top))] = text.encode()
        return found

    def folder(self, kind):
        if kind == "shared" and self.source == HERE:
            return self.target.top / shared_folder(self.target.top, "portals")
        return self.target.folder / "portals" / kind

    def shared_texts(self):
        """The shared portals as the last sync left them."""
        found = read_portals(self.folder("shared"))
        if self.source == HERE:
            # The copies of the portals that come from elsewhere.
            copies = read_portals(self.target.folder / "portals" / "shared")
            found.update((name, copies[name]) for name in self.origins if name in copies)
        return found

    def on_disk(self):
        """The portals as the last sync left them, with the local ones as they are."""
        return Portals(self, self.shared_texts(), read_portals(self.folder("local")))

    def edited(self):
        rows = []
        for row in super().edited():
            rows.append(row)
            if row == f"edited: {self.lock.get('agents')}":
                rows += self.edited_portals()
            elif row.startswith("edited: ") and "/portals/base/" in row:
                step = STEP_NAME.fullmatch(Path(row).stem)
                local = self.step_file(step["skill"], step["number"]) \
                    if step and step["skill"] in getattr(self, "step_changes", {}) \
                    else self.target.folder / "portals" / "local" / Path(row).name
                rows.append(f"  helen writes this one: edit "
                            f"{local.relative_to(self.target.top)}")
            elif re.search(r"/skills/compiled/([^/]+)/SKILL\.md$", row):
                name = row.split("/")[-2]
                folder = (self.target.folder / "skills" / "extensions").relative_to(
                    self.target.top)
                steps = name in getattr(self, "step_changes", {})
                rows += [f"  edit {folder / file}" for file in
                         getattr(self, "extensions", {}).get(name, [f"{name}.md"])
                         if not steps or (self.target.top / folder / file).is_file()]
                if steps:
                    rows.append(f"  edit a file in {self.step_file(name, 'x').parent.relative_to(self.target.top)}"
                                " or [portals.skill-steps] in config.toml")
        return rows

    def edited_portals(self):
        """Which portals of the compiled file differ from their source, and what to edit."""
        text = (self.target.top / self.lock["agents"]).read_text(errors="replace")
        try:
            self.read()
            portals = self.on_disk()
            wanted, found = portals.compiled(), portals_in(text)
        except PortalError as error:
            return [f"  {error}"]
        except SystemExit:
            return []
        differing = [portal for name, portal in portals_in(wanted).items()
                     if name not in found
                     or not same_text(text_in(text, found[name]), text_in(wanted, portal))]
        # A portal around the one that differs has another text too.
        outer = {portal.parent for portal in differing}
        def shared(name):
            if self.source == HERE and name.partition(".")[0] not in self.origins:
                return portals.path_of("shared", name)
            return f"the portal in {portals.giver(name)}"
        rows = [f"  portal {portal.name}: edit {portals.path_of('local', portal.name)}"
                + ("" if portal.name in portals.local else ", or " + shared(portal.name))
                for portal in differing if portal.name not in outer]
        return rows or ["  the edit is outside every portal: put the text in a local portal"]

    def problems(self):
        found = super().problems()
        if not self.lock or not isinstance(self.table, dict):
            return found
        for kind in ("local", "shared") if self.source == HERE else ("local",):
            known, folder = self.lock.get(kind, {}), self.folder(kind)
            here = {name: text_digest(text) for name, text in read_portals(folder).items()
                    if kind == "local" or name in self.names and name not in self.origins}
            found += [f"changed since the last sync: portal {name} in "
                      f"{folder.relative_to(self.target.top)}; run portals sync"
                      for name in sorted({*known, *here}) if known.get(name) != here.get(name)]
        locked = {name: (entry.get("source"), entry.get("ref"))
                  for name, entry in self.lock.get("sources", {}).items()}
        found += [f"changed since the last sync: the source of portal {name}; run portals sync"
                  for name in sorted({*locked, *self.origins})
                  if locked.get(name) != self.origins.get(name)]
        try:
            files, wanted = self.lock.get("files", {}), self.skill_files()
        except SystemExit as stop:
            return [*found, str(stop.code)]
        compiled = self.target.compiled.relative_to(self.target.top)
        stale = {Path(shown).relative_to(compiled).parts[0] for shown, content in wanted.items()
                 if files.get(shown) != hashlib.sha256(content).hexdigest()
                 or ((self.target.top / shown).is_file()
                     and can_run(self.target.top / shown) != can_run(self.source_of(shown)))}
        # A file that the skill does not have any more, and sync would remove.
        stale |= {Path(shown).relative_to(compiled).parts[0] for shown in files
                  if shown not in wanted and Path(shown).is_relative_to(compiled)}
        found += [f"changed since the last sync: skill {name} or its extension; run portals sync"
                  for name in sorted(stale)]
        # An agent reads these through the link of the skill.
        return found + [f"not from helen: {path.relative_to(self.target.top)}"
                        for path in sorted(self.target.compiled.rglob("*"))
                        if (path.is_file() or path.is_symlink()) and CACHE not in path.parts
                        and str(path.relative_to(self.target.top)) not in files]

    def findings(self):
        """The findings that nobody has decided. They are no problems."""
        rules = self.lock.get("rules", {}) if isinstance(self.table, dict) else {}
        if not any(rule["open"] for rule in rules.values()):
            return []
        try:
            self.read()
            portals = self.on_disk()
            return [finding(portals, name, rule) for name, rule in rules.items()
                    if rule["open"] and name in portals.overrides()]
        except SystemExit as stop:
            return [f"cannot show the findings about portals: {stop.code}"]


# ---- portals: findings --------------------------------------------------

# git follows a passage to another file from this many letters and digits on. Its default is
# 40, and a rule can be shorter: tests/test_portals.py has one with 38.
MOVED = 20


def passage_day(top, path, first=1, last=None):
    """(day, commit) of the newest change to some lines, or ("", why it is unknown).
    With -C -C, git gives a line that came from another file the commit that wrote it, and
    not the one that moved it. A line that was only wrapped differently counts as new."""
    if git("rev-parse", "--is-shallow-repository", cwd=top) == "true":
        return "", "the clone is shallow, so the day is unknown"
    if last is not None and last < first:
        return "", "the text is empty"
    done = subprocess.run(
        ["git", "blame", "--line-porcelain", "-w", "-C", f"-C{MOVED}",
         "-L", f"{first},{last or ''}", "--", path],
        cwd=top, capture_output=True, text=True, errors="replace")
    changes, commit, seconds = [], "", 0
    for line in done.stdout.split("\n"):
        if match := re.match(r"([0-9a-f]{40,64}) \d+ \d+", line):
            commit = match[1]
        elif line.startswith("committer-time "):
            seconds = int(line.split(" ")[1])
        elif line.startswith("summary "):
            changes.append((seconds, commit, line[8:]))
    if done.returncode or not changes:
        return "", "git has no commit with it"
    seconds, commit, summary = max(changes)
    day = datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).date().isoformat()
    return day, (f'changed {day} in {commit[:7]} "{summary}"' if commit.strip("0")
                 else f"changed {day}, not committed")


def diff_rows(old, new):
    lines = difflib.unified_diff(bare(old), bare(new), lineterm="", n=1)
    return [f"  {line}" for line in list(lines)[2:] if not line.startswith("@@")]


def finding(portals, name, rule):
    """What a person or an agent needs in order to decide between two texts."""
    here, base = portals.overrides()[name], portals.base_of(name)
    helen = portals.helen_text(name, rendered=True)
    changed = [] if base is None or same_words(base, helen) else [
        f"  base    {portals.path_of('base', name)}, {portals.giver(name)}'s text before. "
        "It changed like this:",
        *diff_rows(base, helen)]
    portal, dot, part = name.partition(".")
    rows = [f"REVIEW  {name}: {rule['open']}",
            "  here    " + (portals.path_of("local", name) if here is not None else
                            f"dropped by [portals.{'skill-steps.' if portals.step(name) else ''}"
                            f"{portal}] in config.toml"),
            *([f"          {rule['here-changed']}"] if rule.get("here-changed") else []),
            f"  helen   skill {portal}, step {portals.step(name)['number']}"
            if portals.step(name) else
            (f"  helen   {MANAGED}/portals/{portal}.md" if portals.giver(name) == "helen" else
             f"  theirs  {portals.giver(name)}: portals/{portal}.md")
            + (f", rule {part}" if dot else ""),
            *([f"          {rule['helen-changed']}"] if rule.get("helen-changed") else []),
            *changed,
            *(["  here to helen:"] if changed else []),
            *diff_rows(here or "", helen),
            "  kept    " + ("the text here (-), until somebody decides" if here is not None
                            else "it is left out, until somebody decides"),
            f"  decide  helen.py portals decide {name} <choice>",
            *(f"            {choice:<12} {meaning}" for choice, meaning in CHOICES.items()
              if here is not None or choice == "local"),
            *(["            to take the text, take it out of `drop` and run portals sync"]
              if here is None else []),
            "  how     skill sort-portals"]
    return "\n".join(rows)


CHOICES = {"take-helen": "helen's text (+) is right",
           "to-helen": "the text here (-) is right in any repository",
           "local": "the text here is true only in this repository",
           "setting": "only a value differs, and config.toml sets it now"}


def carried(here, base, helen):
    """helen's new text with what the repository added to the old one, or None. `here` has to
    be `base` with whole paragraphs before or after it, which `helen` does not have."""
    # A marker is in no paragraph, so it could be lost or cut off from its other one.
    if any(MARKER.match(line) for line in lines_of(here)):
        return None
    parts, old, new = paragraphs(here), paragraph_texts(base), paragraph_texts(helen)
    keys, count = [key for key, _, _ in parts], len(old)
    if not old or len(keys) <= count:
        return None
    if keys[:count] == old:
        added, first, last = keys[count:], parts[count][1], parts[-1][2]
        gap = first - parts[count - 1][2] - 1
    elif keys[-count:] == old:
        added, first, last = keys[:-count], parts[0][1], parts[-count - 1][2]
        gap = parts[-count][1] - last - 1
    else:
        return None
    at_end = keys[:count] == old
    lines, theirs = lines_of(here)[first:last + 1], lines_of(helen)
    while theirs and not theirs[0].strip():
        theirs.pop(0)
    while theirs and not theirs[-1].strip():
        theirs.pop()
    # An indented line belongs to the list item above it, and a row to its table, which can
    # be another one now.
    edge = lines[0] if at_end else lines[-1]
    if lines[0][:1] in (" ", "\t") or edge.lstrip().startswith("|") or set(added) & set(new):
        return None
    # Without a blank line, two paragraphs can become one.
    for blank in dict.fromkeys((min(gap, 1), 1)):
        text = [*theirs, *[""] * blank, *lines] if at_end else \
            [*lines, *[""] * blank, *theirs]
        text = "\n".join(text) + "\n"
        if paragraph_texts(text) == (new + added if at_end else added + new):
            return text
    return None


def merged(here, base, helen):
    """The merge of one rule before a finding is thought of: ("helen", None) when helen's text
    replaces the text here, ("carried", text) when the text here becomes helen's new text with
    the repository's addition, and (None, None) when `judged` decides. `base` is helen's text
    at the last sync without a finding."""
    if base is None or same_words(base, helen) or same_words(here, helen):
        return None, None
    # The file here gets deleted, so it has to have the lines of the base and not only its
    # words.
    if "\n".join(lines_of(here)).strip("\n") == "\n".join(lines_of(base)).strip("\n"):
        return "helen", None
    text = carried(here, base, helen)
    return ("carried", text) if text else (None, None)


def judged(portals, known, adopted, changed, carries=(), defaults=()):
    """The entry of the lock file for each portal or rule of helen's that this repository
    replaces or drops. `known` has the entries from before, `adopted` why a text that sync
    found here was kept, and `changed(name)` gives the days of both texts."""
    rules = {}
    for name, text in portals.overrides().items():
        before = known.get(name)
        texts = {"helen": portals.helen_text(name), "here": text or ""}
        now = {side: meaning_digest(words) for side, words in texts.items()}
        if before:
            # An older helen wrote a digest of the lines. A text whose lines are the same
            # has not changed.
            before = {**before, **{side: now[side] for side, words in texts.items()
                                   if before[side] == text_digest(words)}}
        if name in carries or (text is not None
                               and same_words(text, portals.helen_text(name, rendered=True))):
            reason = ""
        elif before is None:
            reason = adopted.get(name, "")
        elif before["open"]:
            reason = before["open"]
        elif name in defaults and before["helen"] == now["helen"]:
            reason = f"{portals.giver(name)} changed a default in the text that this " \
                "repository " + ("replaces" if text is not None else "drops")
        elif before["helen"] != now["helen"]:
            reason = f"{portals.giver(name)} changed the text that this repository " + (
                "replaces" if text is not None else "drops")
        # "carried" is no decision: the repository can edit what it added.
        elif before["decision"] not in ("", "carried") and before["here"] != now["here"]:
            reason = f"the text here changed after the decision {before['decision']}"
        else:
            reason = ""
        decision = "carried" if name in carries else before["decision"] if before else ""
        rules[name] = {**now, "open": reason, "decision": "" if reason else decision,
                       **(changed(name) if reason else {})}
    return rules


class PortalPlan:
    """What `portals sync` would write."""

    def __init__(self, managed, args):
        self.managed, top = managed, managed.target.top
        # Without a list for it, AGENTS.md belongs to the repository.
        self.place = agents_file(top) if managed.names else managed.lock.get(
            "agents", "AGENTS.md")
        self.path = top / self.place
        self.old = self.path.read_text(errors="replace") if self.path.is_file() else ""
        owned = managed.lock.get("files", {})
        self.replaces = bool(managed.names) and self.path.is_file() \
            and self.place not in owned
        # Text that sync found in a file that helen did not write: {name: text}, and why
        # helen's own text does not replace it.
        self.adopted, self.reasons, self.taken = {}, {}, []
        with tempfile.TemporaryDirectory() as scratch:
            if managed.source == HERE:
                if args.source_dir:
                    sys.exit("--from is for a source that is a repository")
                self.setup = Setup(HERE, {}, read_portals(managed.folder("shared")), {}, True)
                self.commit, self.checkout = None, top
            else:
                self.setup, self.commit = load_setup(managed, args, scratch)
                self.checkout = Path(git("rev-parse", "--show-toplevel", cwd=args.source_dir)
                                     if args.source_dir else Path(scratch) / "source")
            self.sources, self.checkouts = self.load_origins(args, Path(scratch))
            self.local = read_portals(managed.folder("local"))
            if self.replaces:
                self.adopt()
            old = read_portals(managed.target.folder / "portals" / "shared")
            steps = managed.step_files()
            self.step_moves, self.unsure = {}, set()
            for skill in managed.step_changes:
                # What the lock file has for a step follows that step of helen's skill.
                for then, now in managed.moves_of(skill).items():
                    if now is None:
                        self.unsure.add(f"{skill}.step-{then}")
                    elif now != then:
                        self.step_moves[f"{skill}.step-{now}"] = f"{skill}.step-{then}"
            self.portals = Portals(managed, self.setup.texts, {**self.local, **self.adopted},
                                   old, steps)
            self.known, moved, renames = self.followed()
            found = managed.moved_since(steps, [
                f"{old}: its text is now {new}" for old, new in sorted(renames.items())
                if not STEP_NAME.fullmatch(old)])
            if getattr(args, "renamed", False):
                # Without --update, sync can read the helen of before the rename. With the
                # files as they are now, nothing left to confirm is no fault.
                if not found and not args.update and not args.source_dir \
                        and managed.source != HERE:
                    sys.exit("--renamed is for what helen moved, and the commit in the lock "
                             "file moved nothing that is used here. Add the options of the run "
                             "that said so, such as --update")
            elif found:
                managed.refuse_moved(found, args.update)
            self.portals.moved = moved
            self.outdated, self.carries = self.merges()
            if self.outdated or self.carries:
                for name in self.outdated.values():
                    del (steps if self.portals.step(name) else self.local)[name]
                for name, text in self.carries.items():
                    (steps if self.portals.step(name) else self.local)[name] = text
                self.portals = Portals(managed, self.setup.texts,
                                       {**self.local, **self.adopted}, old, steps)
                self.portals.moved = moved
            self.rules = judged(self.portals, self.known, self.reasons,
                                self.changed, self.carries, self.defaults())
        self.skills = managed.skill_files(self.portals.steps)
        # Another source than the one of the lock file is read at its newest commit.
        self.at_locked_commit = managed.lock and not args.update and not args.source_dir \
            and managed.lock.get("source") == managed.source
        # With an empty list, the file stays as it is and belongs to the repository.
        self.text = self.portals.compiled() if managed.names else self.old
        # helen has no copy of its own portals.
        self.shared = {
            self.portals.path_of("shared", name): text
            for name, text in self.portals.shared.items()
            if managed.source != HERE or name in managed.origins}
        self.bases = self.portals.new_bases(self.rules)
        self.removed = sorted(set(owned) - {self.place, *self.shared, *self.skills,
                                            *self.bases})
        self.gives_up = not managed.names and self.place in owned

    def load_origins(self, args, scratch):
        """Put the portals that come from other repositories into `setup`. Returns
        ({portal: what the lock file keeps about its source}, {portal: its checkout})."""
        managed, clones, sources, checkouts = self.managed, {}, {}, {}
        for name, (source, ref) in managed.origins.items():
            commit = None if args.update else managed.locked_origin(name).get("commit")
            key = source, ref, commit
            if key not in clones:
                folder = scratch / f"other-{len(clones)}"
                folder.mkdir()
                clones[key] = clone(f"https://github.com/{source}", ref, commit, folder)
            checkout, commit = clones[key]
            path = checkout / shared_folder(checkout, "portals") / f"{name}.md"
            if not path.is_file():
                sys.exit(f"{source} has no portal {name}")
            if not Path(os.path.realpath(path)).is_relative_to(os.path.realpath(checkout)):
                sys.exit(f"{name}.md is a link out of {source}")
            self.setup.texts[name] = path.read_text()
            strange = [rule for rule in readable_portals(self.setup.texts[name],
                                                         f"{source}'s portal {name}")
                       if not rule.startswith(f"{name}.")]
            if strange:
                sys.exit(f"{source}'s portal {name} has a marker named {strange[0]}: each "
                         f"name in it has to start with {name}.")
            sources[name] = {"source": source, "ref": ref, "commit": commit}
            checkouts[name] = checkout
        return sources, checkouts

    def rule_moves(self):
        """{name at the last sync: name now} of the rules and portals that this repository
        has an entry for, and whose text helen has under another name. Names can swap."""
        shared = self.portals.shared
        slots = dict(shared)
        for name, text in shared.items():
            slots.update((rule, text_in(text, place))
                         for rule, place in portals_in(text).items())
        digests = {name: {meaning_digest(text), text_digest(text)}
                   for name, text in slots.items()}
        old_texts = {}
        for name, text in self.portals.old_shared.items():
            old_texts[name] = text
            old_texts.update((rule, text_in(text, place)) for rule, place
                             in readable_portals(text, f"the copy of {name}").items())
        before = {name: {meaning_digest(text)} for name, text in old_texts.items()}
        entries = {name: entry for name, entry in self.managed.lock.get("rules", {}).items()
                   if not STEP_NAME.fullmatch(name)}
        found = {name: name for name, entry in entries.items()
                 if entry["helen"] in digests.get(name, ())}

        def free(name, place):
            return place.count(".") == name.count(".") and place not in found.values()

        # The same text. Not in a rule that had it before too.
        for name, entry in entries.items():
            if name not in found:
                places = [place for place in slots
                          if free(name, place) and entry["helen"] in digests[place]
                          and entry["helen"] not in before.get(place, ())]
                if places:
                    found[name] = places[0]
        # A reworded one: the closest to the base, among the names that have a new text.
        # Without a copy of the last portals, nobody knows which texts are new.
        def close_to(one, other):
            return difflib.SequenceMatcher(
                None, " ".join(paragraph_texts(one)).split(),
                " ".join(paragraph_texts(other)).split(), autojunk=False).ratio()

        for name in entries if old_texts else ():
            base = self.portals.base_of(name)
            if name in found or base is None:
                continue
            close = {}
            for place in slots:
                if not free(name, place) or place != name and place in old_texts \
                        and close_to(old_texts[place], slots[place]) >= SAME_RULE:
                    continue
                portal = place.partition(".")[0]
                there = self.portals.helen_text(place, rendered=True) \
                    if portal in self.portals.rendered else slots[place]
                ratio = close_to(base, there)
                if ratio >= SAME_RULE:
                    close[place] = ratio
            if close:
                found[name] = name if name in close else max(close, key=close.get)
        return {name: place for name, place in found.items() if name != place}

    def followed(self):
        """(the rules of the lock file, under the names that they have now, {new name: old
        name}, {old name: new name} of those that helen still has something under)."""
        before = self.managed.lock.get("rules", {})
        known, moved = dict(before), {}
        # All steps at once, because two can swap their numbers.
        # What was for a removed step stays, and gives a finding, unless another step's
        # record takes its name.
        for name in self.step_moves.values():
            known.pop(name, None)
        for new, old in self.step_moves.items():
            if old in before:
                known[new], moved[new] = before[old], old
        shared = self.portals.shared
        there = set(shared).union(*(self.portals.rules(name) for name in shared))
        rules = self.rule_moves()
        # What was under the old name stays, for a repository that keeps its file there.
        # A name that has its own record keeps it, unless the file there is the one from the
        # other name: then there is a finding, and none is lost.
        here, taken = self.portals.overrides(), {}
        for old, new in rules.items():
            if new in before and new not in rules and new in here:
                taken[old] = new
                if here[new] is None or before[old]["here"] \
                        not in (meaning_digest(here[new]), text_digest(here[new])):
                    continue
            known[new], moved[new] = before[old], old
        for old in sorted(set(known) - there - set(rules)):
            if STEP_NAME.fullmatch(old) and old.rpartition(".step-")[0] not in shared:
                continue
            new, _ = renamed(shared, self.portals.old_shared, known, old)
            if new in self.portals.overrides() and new not in known:
                known[new], moved[new] = known.pop(old), old
        return known, moved, {old: new for old, new in rules.items()
                              if old in there and old in here or old in taken}

    def defaults(self):
        """The rules whose text with the settings is not what it was at the last sync, while
        this repository set nothing differently: helen changed a default."""
        config, found = self.managed.lock.get("config", {}), set()
        for name in self.portals.overrides():
            portal = name.partition(".")[0]
            if name not in self.known or self.portals.step(name) \
                    or config.get(portal) != self.managed.table.get(portal):
                continue
            base = self.portals.base_of(name)
            if base is not None \
                    and not same_words(base, self.portals.helen_text(name, rendered=True)):
                found.add(name)
        return found

    def merges(self):
        """What `merged` does without a finding, for the local portals that had none:
        ({path from the top: name} of those that helen's text replaces, {name: new text} of
        those that keep an addition)."""
        known, gone, carries = self.known, {}, {}
        for name, text in self.portals.overrides().items():
            rule = known.get(name)
            if text is None or name in self.adopted or name in self.unsure or not rule \
                    or rule["open"]:
                continue
            # A value that this repository set differently is no change of helen's text,
            # and with a new value `judged` cannot tell which of the two changed.
            theirs, portal = self.portals.helen_text(name), name.partition(".")[0]
            config = self.managed.lock.get("config", {})
            if rule["helen"] in (meaning_digest(theirs), text_digest(theirs)) \
                    or config.get(portal) != self.managed.table.get(portal):
                continue
            side, new = merged(text, self.portals.base_of(name),
                               self.portals.helen_text(name, rendered=True))
            # Only a text that stayed as it was at the last sync is deleted. One that was
            # written since can be there to say the old text on purpose. A carried text is
            # not held back, so that somebody can edit an addition and update in one step.
            if side == "helen" and rule["here"] in (meaning_digest(text), text_digest(text)):
                gone[self.portals.path_of("local", name)] = name
            elif side == "carried":
                carries[name] = new
        return gone, carries

    def adopt(self):
        """Take over the portals that somebody marked in the file that is there."""
        portals = readable_portals(self.old, self.place)
        for name in self.managed.names:
            after = self.managed.settings.get(name, {}).get("after", {})
            added = [item for items in after.values() if isinstance(items, list)
                     for item in items] if isinstance(after, dict) else []
            for entry in [name, *added]:
                if entry in portals and entry not in self.setup.texts \
                        and entry not in self.local:
                    self.adopted[entry] = text_in(self.old, portals[entry]) + "\n"
        shared = Portals(self.managed, self.setup.texts, {**self.local, **self.adopted})
        for name in shared.shared:
            rules = [rule for rule in shared.rules(name) if rule in portals]
            for entry in rules or [name] * (name in portals):
                if entry not in shared.overrides():
                    self.choose(entry, portals[entry], shared)

    def choose(self, name, portal, shared):
        """Keep the text that is here, unless helen's was changed on a later day."""
        text = text_in(self.old, portal)
        if same_words(text, shared.helen_text(name, rendered=True)):
            return
        here, _ = passage_day(self.managed.target.top, self.place, portal.first, portal.last)
        helen, _ = self.helen_day(name)
        if here and helen > here:
            self.taken.append((name, here, helen))
            return
        self.adopted[name] = text + "\n"
        self.reasons[name] = (
            "nobody knows which text is newer" if not here or not helen else
            "the text here is newer than helen's" if here > helen else
            "the text here and helen's changed on the same day")

    def helen_day(self, name):
        portal, dot, _ = name.partition(".")
        if portal not in self.setup.texts:
            # A step of a skill has no day.
            return "", ""
        text = self.setup.texts[portal]
        lines = [portals_in(text)[name].first, portals_in(text)[name].last] if dot else []
        checkout = self.checkouts.get(portal, self.checkout)
        return passage_day(checkout, f"{shared_folder(checkout, 'portals')}/{portal}.md", *lines)

    def changed(self, name):
        """When both texts of a finding changed, in words."""
        top = self.managed.target.top
        if name in self.adopted:
            portal = portals_in(self.old)[name]
            here = passage_day(top, self.place, portal.first, portal.last)[1]
        elif name in self.local:
            here = passage_day(top, self.portals.path_of("local", name))[1]
        else:
            here = ""
        return {"here-changed": here, "helen-changed": self.helen_day(name)[1]}

    def key(self):
        """As Plan.key: "" when sync changes only what it wrote itself."""
        if not self.replaces or not self.managed.names:
            return ""
        return hashlib.sha256(json.dumps([self.old, self.text, self.adopted]).encode()
                              ).hexdigest()[:10]

    def changed_skills(self):
        top = self.managed.target.top
        return {shown: content for shown, content in self.skills.items()
                if (top / shown).is_symlink() or not (top / shown).is_file()
                or (top / shown).read_bytes() != content
                or can_run(top / shown) != can_run(self.managed.source_of(shown))}

    def given_up_skills(self):
        """The names of the skills that sync compiled before, and does not any more."""
        folder = self.managed.target.compiled.relative_to(self.managed.target.top)
        return {Path(shown).relative_to(folder).parts[0] for shown in self.removed
                if Path(shown).is_relative_to(folder)}

    def blocked(self):
        """What sync never writes to or deletes from: a folder of a compiled skill that is a
        link, because its files are those of another folder, a folder in place of a file, and
        a file in place of a folder. A file that sync removes first is in nobody's way."""
        target, found = self.managed.target, set()
        gone = {target.top / shown for shown in self.removed}
        emptied = {folder for path in gone for folder in path.parents}
        for shown in [*self.skills, *self.removed]:
            path = target.top / shown
            if path.is_relative_to(target.compiled):
                found |= {folder for folder in path.parents
                          if folder.is_relative_to(target.compiled)
                          and (folder.is_symlink() or folder.is_file() and folder not in gone)}
                if path.is_dir() and not path.is_symlink() and any(
                        inside not in emptied and CACHE not in inside.parts
                        and (inside not in gone
                             or inside.is_dir() and not inside.is_symlink())
                        for inside in [path, *path.rglob("*")]):
                    found.add(path)
        return sorted(str(path.relative_to(target.top)) for path in found)

    def in_the_way(self):
        """The files at the places of compiled skills that sync did not write."""
        top, owned = self.managed.target.top, self.managed.lock.get("files", {})
        return [shown for shown in self.changed_skills() if shown not in owned
                and ((top / shown).is_symlink() or (top / shown).is_file())]

    def left_out(self):
        """The passages of the old file that the new one does not have."""
        new = " ".join(passages(self.text))
        return [passage for passage in passages(self.old) if passage not in new]

    def new_findings(self):
        known = self.managed.lock.get("rules", {})
        return [name for name, rule in self.rules.items()
                if rule["open"] and not known.get(name, {}).get("open")]

    def unneeded(self):
        """The local portals that say what helen's text says."""
        return [f"{self.portals.path_of('local', name)} is the same as helen's text now: "
                "delete it, and run portals sync"
                for name, text in self.portals.overrides().items() if text is not None
                and same_words(text, self.portals.helen_text(name, rendered=True))]


def passages(text):
    """The paragraphs, list items, headings and rows of a text, each on one line, without
    the markers of portals."""
    found = [[]]
    for line in lines_of(text):
        words = line.split()
        if MARKER.match(line) or not words:
            found.append([])
            continue
        if re.match(r"\s*([-*+]|\d+[.)]|#{1,6}|\|)(\s|$)", line):
            found.append([])
        found[-1] += words
    return [" ".join(words) for words in found if words]


def cmd_portals_compare(args):
    managed = managed_for(Target(args.repo), args.kind)
    managed.read()
    plan = PortalPlan(managed, args)
    if plan.replaces and managed.names:
        print(f"{plan.place} would be compiled from portals")
        for name, here, helen in plan.taken:
            print(f"  {name}: helen's text is from {helen} and would replace the one here, "
                  f"from {here}")
        for name in plan.adopted:
            print(f"  {name}: the text here would go to {plan.portals.path_of('local', name)}")
        lost = plan.left_out()
        print("  passages of the old file that the new one does not have:")
        for passage in lost or ["(nothing)"]:
            print(f"  - {passage}")
    if plan.text != plan.old:
        print(f"the whole change to {plan.place}:")
        show_change(plan.old, plan.text)
    skills = plan.changed_skills()
    for shown, content in skills.items():
        print(f"{shown} would change:")
        path = managed.target.top / shown
        show_change(path.read_text(errors="replace") if path.is_file() else "",
                    content.decode(errors="replace"))
    for shown in plan.removed:
        print(f"{shown}, which sync wrote, would be removed")
    for shown in plan.outdated:
        print(f"{shown} would be removed: it has the text that helen's had before")
    for name, text in plan.carries.items():
        shown = plan.portals.path_of("local", name)
        print(f"{shown} would get helen's new text, with what was added here:")
        show_change((managed.target.top / shown).read_text(), text)
    for name in plan.new_findings():
        print("\n" + finding(plan.portals, name, plan.rules[name]))
    if plan.key():
        print("\nA passage that is left out is gone after the sync, except in git. To go on, "
              "run portals sync\nwith the same options and --seen " + plan.key())
    elif plan.text == plan.old and not (plan.removed or plan.outdated or plan.carries or skills):
        print(f"nothing changes in {plan.place}")
    else:
        print("\nTo go on, run portals sync with the same options")
    return 0


def write_changed(top, shown, text):
    path = top / shown
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        # Writing through it would change the file that it leads to (§21).
        path.unlink()
    if not path.is_file() or path.read_text() != text:
        path.write_text(text)
        print(f"wrote {shown}")


def write_portals_lock(managed, origin, portals, rules, files):
    """`origin` is what the lock file says about the commit of helen."""
    # The hashes of the copies in the config folder are in `files`.
    shared = {} if managed.source != HERE else {"shared": {
        name: text_digest(text) for name, text in sorted(portals.shared.items())
        if name not in managed.origins}}
    managed.lock_file.write_text(json.dumps({
        "source": managed.source, **origin, "format": PORTALS, "config": managed.table,
        "agents": files[0], "rules": rules, **shared,
        **({"repository": managed.repository} if managed.skills else {}),
        **({"skill-steps": managed.titles} if managed.titles else {}),
        "local": {name: text_digest(text) for name, text in sorted(portals.local.items())},
        "files": {shown: digest(managed.target.top / shown) for shown in files[1:]}},
        indent=2) + "\n")


def cmd_portals_sync(args):
    managed = managed_for(Target(args.repo), args.kind)
    managed.read()
    top, edits = managed.target.top, managed.edited()
    if edits and not args.force:
        sys.exit("refusing to overwrite:\n  " + "\n  ".join(edits)
                 + "\nPut the change in the file that is named, then run portals sync with "
                 "--force")
    if args.force:
        # After `edited`, which reads the settings and the lock file again.
        managed.repository = repository_name(managed.target)
    plan = PortalPlan(managed, args)
    check_not_older(managed, plan.setup, args.force)
    if plan.key() and args.seen != plan.key():
        sys.exit(f"this changes what this repository has: {plan.place}\nRun portals compare "
                 "with the same options, read it, and pass the key that it prints with "
                 "--seen")
    if plan.key() and not_in_git(plan.path):
        sys.exit(f"refusing to replace {plan.place}: the last commit does not hold it as "
                 "it is")
    if plan.blocked():
        sys.exit("this is a link, or a file or folder in place of the other, so sync does not "
                 "touch it:\n  "
                 + "\n  ".join(plan.blocked()) + "\nRemove it, and run portals sync again")
    if plan.in_the_way() and not args.force:
        sys.exit("already there and not made by sync:\n  " + "\n  ".join(plan.in_the_way())
                 + "\nMove what you need out of them. Then run portals sync with --force")
    # `sync` links the other skills.
    relinked = {*managed.skills, *plan.given_up_skills()} & set(managed.target.skills)
    if relinked:
        check_links_free(managed.target, (), relinked)
    # Nothing is refused from here on.
    for shown in plan.removed:
        (top / shown).unlink(missing_ok=True)
        print(f"removed {shown}, which is not listed any more")
        for folder in (top / shown).parents:
            if folder == managed.target.folder or folder.is_symlink():
                break
            if folder.is_dir():
                if any(path.name != CACHE for path in folder.iterdir()):
                    break
                shutil.rmtree(folder)
    for shown, content in plan.changed_skills().items():
        path = top / shown
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink():
            # Writing through it would change the file that it leads to (§21).
            path.unlink()
        path.write_bytes(content)
        mode = path.stat().st_mode & ~0o111
        path.chmod(mode | 0o111 if can_run(managed.source_of(shown)) else mode)
        print(f"wrote {shown}")
    for name, text in plan.adopted.items():
        write_changed(top, plan.portals.path_of("local", name), text)
    for shown in plan.outdated:
        (top / shown).unlink()
        print(f"removed {shown}: it had the text that helen's had before, so helen's new "
              "text replaces it")
    for name, text in plan.carries.items():
        shown = plan.portals.path_of("local", name)
        write_changed(top, shown, text)
        print(f"carried: {shown} now has helen's new text, and what was added here")
    for shown, text in {**plan.shared, **plan.bases}.items():
        write_changed(top, shown, text)
    written = [*plan.shared, *plan.bases, *plan.skills]
    if managed.names:
        write_changed(top, plan.place, plan.text)
        written.append(plan.place)
    elif plan.gives_up:
        print(f"{plan.place} stays as it is, and helen does not write it any more")
    write_portals_lock(managed, {"sources": plan.sources} if managed.source == HERE
                       and plan.sources else {} if managed.source == HERE else {
        "commit": plan.commit,
        **({"version": plan.setup.version} if plan.setup.version else {}),
        **compared(managed.lock, plan.at_locked_commit),
        **({"sources": plan.sources} if plan.sources else {})}, plan.portals, plan.rules,
        [plan.place, *written])
    for link, skill in managed.target.links().items():
        if link.name in relinked and skill.is_dir():
            link_skill(managed.target, link, skill)
    if managed.skills:
        print(f"compiled {len(managed.skills)} skill(s)")
    print(f"synced {len(managed.names)} portal(s) from "
          + ("this repository" if managed.source == HERE else
             f"helen {plan.commit[:12]}" if plan.commit else "uncommitted edits"))
    for name, rule in plan.rules.items():
        if rule["open"]:
            print("\n" + finding(plan.portals, name, rule))
    for note in plan.unneeded():
        print(f"left to do: {note}")
    for name in managed.skills:
        if not managed.adds_to(name):
            print(f"left to do: {name} has no extension and no changed step here, so take "
                  "it out of `skills` in [portals]")
    return 0


def cmd_portals_decide(args):
    """Settle one finding, and compile again from the files that are here."""
    managed, name = managed_for(Target(args.repo), args.kind), args.name
    managed.read()
    rule = managed.lock.get("rules", {}).get(name)
    if not rule or not rule["open"]:
        sys.exit(f"there is no open finding about {name}")
    # With `setting`, the table has changed, and that is no reason to stop.
    if managed.edited() or any(row.startswith("changed since") for row in managed.problems()):
        sys.exit("the files of the portals changed since the last sync: run portals check")
    # Refuses now, and not after something is deleted.
    managed.skill_files()
    portals, top = managed.on_disk(), managed.target.top
    shown = portals.path_of("local", name)
    here = portals.overrides().get(name)
    if here is None and args.choice != "local":
        sys.exit(f"{name} is dropped in config.toml. To take helen's text, take it out of "
                 "`drop` and run portals sync. To leave it out, choose local")
    if args.choice == "setting" and not same_words(
            here, portals.helen_text(name, rendered=True)):
        sys.exit("helen's text with the settings in config.toml still differs from "
                 f"{shown}. Set the value there first")
    if args.choice == "take-helen" and not_in_git(top / shown):
        sys.exit(f"refusing to remove {shown}: the last commit does not hold it as it is. "
                 "Commit it first")
    if args.choice in ("take-helen", "setting"):
        (top / shown).unlink()
        print(f"removed {shown}")
        portals = managed.on_disk()
    rules = {entry: known for entry, known in managed.lock["rules"].items()
             if entry in portals.overrides()}
    if name in rules:
        rules[name] = {"helen": rule["helen"], "here": rule["here"], "open": "",
                       "decision": args.choice}
    lock = managed.lock
    if managed.names:
        write_changed(top, lock["agents"], portals.compiled())
    # A decision about a step changes a compiled skill.
    for path, content in managed.skill_files().items():
        if (top / path).read_bytes() != content:
            (top / path).write_bytes(content)
            print(f"wrote {path}")
    # The lock file takes the settings of now. So each base of a portal whose table changed
    # has to be rendered with them, as `sync` does, or `sync` would later take an old value
    # for a text that nobody changed.
    config = lock.get("config", {})
    fresh = {entry: known for entry, known in rules.items()
             if entry == name or not known["open"]
             and config.get(entry.partition(".")[0])
             != managed.table.get(entry.partition(".")[0])}
    bases = portals.new_bases(fresh)
    folder = str(Path(portals.path_of("base", "x")).parent)
    for path, text in bases.items():
        write_changed(top, path, text)
    old = [path for path in lock["files"] if str(Path(path).parent) == folder]
    # The other rules keep theirs, so that the next sync merges them.
    others = {portals.path_of("base", entry) for entry in rules if entry not in fresh}
    for path in sorted(set(old) - set(bases) - others):
        (top / path).unlink(missing_ok=True)
    write_portals_lock(managed, {key: lock[key] for key in ("commit", "version", "updated",
                                                   "sources") if key in lock}, portals, rules,
                       [lock["agents"], *(path for path in lock["files"]
                                          if path not in old or path in others - set(bases)),
                        *bases])
    print(f"decided {name}: {args.choice}")
    if args.choice == "to-helen":
        print(f"left to do: open a pull request to helen with the text of {shown}. When "
              "helen has it, portals sync says that the file is not needed any more")
    return 0


# ---- the command line -------------------------------------------------

# The description that --help prints for the command of each kind, and what a part of
# one says beyond the sentences that every kind's parts share. A kind that is not here,
# as one that only a newer helen has, gets the plain sentence for its command.
KIND_ABOUT = {
    "actions": "Compare, write and check the workflows that `config.toml` lists. They go "
               "in .github/workflows/, and sync sets the versions of the actions that "
               "they use.",
    "templates": "Compare, write and check the templates of pull requests and issues. "
                 "Each file says where it goes with a line `#: path: `, and the forms that "
                 "are not listed stay as they are.",
    "hooks": "Compare, write and check the hooks of Claude Code. sync writes the scripts "
             "into .agents/hooks/, and adds what runs them to `.claude/settings.json`, and "
             "takes the entry out again with the script.",
    "rules": "Compare, write and check the rules of Claude Code. They go into "
             ".claude/rules/helen/, beside your rules, and never over them.",
    "checks": "Compare, write and check the check scripts. They go into "
              "`.agents/checks/`, for your CI, git hooks or recipes to run; sync runs "
              "none of them.",
    "portals": "Compare, write and check the portals that `AGENTS.md` is compiled from. "
               "They are helen's shared portals and your local ones, and sync copies the "
               "shared ones to `portals/shared/`.",
}
PART_NOTES = {
    ("actions", "sync"): "It never changes a setting or a secret on GitHub: it prints "
                         "what is left to do there.",
    ("checks", "sync"): "It names each file elsewhere in the repository that has the name "
                        "of one of these checks, because such a file is often an older "
                        "copy.",
    ("portals", "compare"): "It prints each passage that would be lost, and each new "
                            "finding.",
    ("portals", "sync"): "It compiles `AGENTS.md` from them. When your text of a rule and "
                         "helen's differ, it keeps yours and prints a finding, for "
                         "`portals decide` to settle.",
}


def add_kind(commands, kind):
    """The command line of one kind of file."""
    parent = commands.add_parser(
        kind.name, help=f"compare, write and check {kind.word}s",
        description=KIND_ABOUT.get(kind.name, f"Compare, write and check {kind.word}s."))
    parts = parent.add_subparsers(dest="part", required=True)
    about = {
        "list": f"Print helen's {kind.word}s, with their settings and defaults. It works "
                "only in a helen checkout, and writes nothing.",
        "compare": "Print what sync would change, and change nothing. For a file that "
                   "helen did not write, it also prints a key; sync changes such a file "
                   "only with `--seen KEY`.",
        "sync": f"Write the {kind.word}s that `config.toml` lists, and remove the ones "
                "that sync wrote before and that are no longer listed. It refuses to "
                "overwrite a file that was edited, unless `--force`.",
        "check": f"Do the part of helen.py check that is about the {kind.word}s. It "
                 "changes nothing and uses no network.",
    }
    made, portals = {}, kind.name == "portals"
    for name, function, text in (
            ("list", cmd_offer, f"list this checkout's {kind.word}s"),
            ("compare", cmd_portals_compare if portals else cmd_compare,
             "say what sync would change in what is there"),
            ("sync", cmd_portals_sync if portals else cmd_write,
             f"write the configured {kind.word}s"),
            ("check", cmd_verify, f"check the {kind.word}s")):
        description = about[name]
        if (kind.name, name) in PART_NOTES:
            description += " " + PART_NOTES[(kind.name, name)]
        made[name] = parts.add_parser(name, help=text, description=description)
        several = name in ("compare", "check")
        made[name].set_defaults(
            run=each_repository(function) if several else function, kind=kind)
        if several:
            made[name].add_argument("--repo", action="append",
                                    help="the repository; repeat it for more")
        elif name == "sync":
            made[name].add_argument("--repo", default=".", help="the repository")
    for command in (made["compare"], made["sync"]):
        command.add_argument("--update", action="store_true",
                             help="move to the newest commit of the source")
        command.add_argument("--from", dest="source_dir", metavar="DIR",
                             help="take them from this checkout of the source")
    made["sync"].add_argument("--force", action="store_true",
                              help="overwrite edited files that sync wrote, and newer ones")
    for command in (made["compare"], made["sync"]) if portals else ():
        command.add_argument("--renamed", action="store_true",
                             help="your names of rules and numbers of steps are those of the "
                                  "newer helen")
    made["sync"].add_argument("--seen", metavar="KEY",
                              help="the key that compare printed")
    if portals:
        deciding = parts.add_parser(
            "decide", help="settle a finding of sync",
            description="Settle a finding that portals sync printed, and compile "
                        "`AGENTS.md` again. `take-helen` takes helen's text and deletes "
                        "your file, which has to be committed first; `to-helen` keeps "
                        "yours, and you open a pull request to helen with it; `local` "
                        "keeps yours for this repository; `setting` is for the case where "
                        "only a value differs, and you set it in `config.toml`. A decision "
                        "holds until one of the two texts changes.")
        deciding.add_argument("name", help="the portal or rule, as the finding names it")
        deciding.add_argument("choice", choices=list(CHOICES),
                              help="what to do with your text")
        deciding.add_argument("--repo", default=".", help="the repository")
        deciding.set_defaults(run=cmd_portals_decide, kind=kind)


def build_parser():
    """The command line of helen.py. Every command describes itself in --help."""
    parser = argparse.ArgumentParser(prog="helen.py",
                                     description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser(
        "list", help="list this checkout's skills",
        description="Print each skill of this helen checkout: its name, the path of its "
                    "SKILL.md, and its description. It works only in a helen checkout, and "
                    "writes nothing.")
    listing.set_defaults(run=cmd_list)
    adding = commands.add_parser(
        "add", help="list one more skill, remove the old copy, and sync",
        description="Add a skill to the list in `config.toml`, remove your repository's "
                    "skill of the same name, and run sync. It refuses to remove your skill "
                    "if the skill has uncommitted changes, or if it can be newer than "
                    "helen's. When add refuses, it has changed nothing.")
    adding.add_argument("skill", help="the name of one of helen's skills")
    adding.add_argument("--force", action="store_true",
                        help="replace a skill that is newer, and edited copies")
    adding.set_defaults(run=cmd_add)
    syncing = commands.add_parser(
        "sync", help="copy the configured skills in",
        description="Copy the skills that `config.toml` lists, and link them into "
                    "`.agents/skills/`. It links `.claude/skills` to that folder too, when "
                    "nothing is at that path. It refuses to overwrite a copy that was "
                    "edited, or to replace a skill with an older version, unless `--force`.")
    syncing.add_argument("--force", action="store_true",
                         help="overwrite edited copies, and newer ones")
    syncing.add_argument("--all", action="store_true",
                         help="also sync the workflows, templates, hooks and so on")
    syncing.set_defaults(run=cmd_sync)
    for command in (adding, syncing):
        command.add_argument("--repo", default=".",
                             help="the repository to write to")
        command.add_argument("--update", action="store_true",
                             help="move to the commit `ref` names now")
        command.add_argument("--from", dest="source_dir", metavar="DIR",
                             help="copy from this local helen checkout")
    check = commands.add_parser(
        "check", help="check the copies and links",
        description="Report each problem with the copies, the links, the extensions, and "
                    "the workflows, templates, hooks, rules, checks and portals from helen. "
                    "It prints the open findings about portals too, which are no problem. "
                    "It changes nothing and uses no network.")
    check.add_argument("--repo", action="append",
                       help="the repository to check; repeat it for more")
    check.set_defaults(run=each_repository(cmd_check))
    for kind in KINDS.values():
        add_kind(commands, kind)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    for name in list(os.environ):
        # A git hook exports these, and they would redirect every git call.
        if name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                    "GIT_COMMON_DIR", "GIT_PREFIX"):
            del os.environ[name]
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
