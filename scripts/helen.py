#!/usr/bin/env python3
"""List helen's skills, copy chosen ones into a repository, and check the
copies. Do the same for GitHub Actions workflows.

  helen.py list
  helen.py add <skill> [--repo DIR] [--update] [--from DIR]
  helen.py sync  [--repo DIR] [--update] [--from DIR] [--force]
  helen.py check [--repo DIR]
  helen.py actions list
  helen.py actions compare [--repo DIR] [--update] [--from DIR]
  helen.py actions sync    [--repo DIR] [--update] [--from DIR] [--force]
                           [--seen KEY]
  helen.py actions check   [--repo DIR]

`list` prints each skill of the helen checkout this file is in: its name,
the path of its SKILL.md, and its description.

`add`, `sync` and `check` act on a repository's config folder, `.helen/` or
`.agents/.helen/` at its top (having both is an error):

  config.toml             written by hand; see below
  lock.json               written by sync: the helen commit, file hashes
  helen.py               written by sync: a copy of this file, so the
                          repository can run `check` with no helen checkout
  skills/remote/<name>/   written by sync: exact copies of helen's skills
  skills/extensions/<name>.md   this repository's additions to a shared skill
  skills/local/<name>/    skills only this repository has

config.toml:

  skills = ["use-a-worktree"]                      # required
  source = "https://github.com/NireBryce/helen"   # optional, this default
  ref = "main"                                     # optional, this default

`sync` copies the listed skills from the commit in lock.json. With no lock
file, or with --update, it takes the commit `ref` names and records it. It
then links every remote and local skill into `.agents/skills/`, and creates
the `.claude/skills` link to that directory when the path is free. When it is
not, sync changes nothing there, and names the skills that Claude Code does not
see. --from
copies from a local helen checkout instead, uncommitted edits included;
`check` fails on a copy of uncommitted edits, so one cannot land unnoticed.
sync refuses to overwrite a remote copy that was edited, unless --force.

`add` puts one more skill in the `skills` list of config.toml, removes the
repository's own skill of that name, and syncs. That skill is
`.agents/skills/<name>`, or `skills/local/<name>` in the config folder. It
removes only what git can give back: it refuses when a file there is changed,
untracked or ignored. When it refuses, it has changed nothing. Without --update
it takes the skill from the commit in lock.json, so that no other skill
changes. Scripts and tests that the old skill kept elsewhere stay.

`check` changes nothing and uses no network. It fails when a file differs
from the lock, a listed skill is missing, a link is missing or wrong, an
extension names a skill that is not listed, or `.claude/skills` exists and a
skill cannot be reached through it. With an [actions] table in config.toml it
checks that too.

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
  "helen"        the workflows and versions in helen's `actions/`
  "owner/name"   another repository on GitHub. Its workflows are copied as they
                 are, and its versions are the ones that they use. Another owner
                 than this repository's has to be in `trusted`, because a workflow
                 can read the secrets of the repository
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
that key, --seen KEY, and only when git holds the workflow that it replaces.

`actions check` changes nothing and uses no network. It fails when a file differs
from the lock, [actions] changed since the last sync, or a workflow uses an action
that is not pinned to a commit. With `pins` it also fails when the version of an
action is not the one in the lock.

Exit status: 0; 1 on a refusal or a failed check; 2 on usage.
Python 3.11+, standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

CONFIG_DIRS = (".helen", ".agents/.helen")
DEFAULT_SOURCE = "https://github.com/NireBryce/helen"
SKILL_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
CACHE = "__pycache__"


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


def shared_skills(checkout):
    """{skill name: directory} over every plugin of a helen checkout."""
    found = {}
    for skill_file in sorted(checkout.glob("plugins/*/skills/*/SKILL.md")):
        name = skill_file.parent.name
        if name in found:
            sys.exit(f"two plugins hold a skill named {name}")
        found[name] = skill_file.parent
    return found


def cmd_list(_args):
    skills = shared_skills(Path(__file__).resolve().parent.parent)
    if not skills:
        sys.exit("no skills here; run `list` from a helen checkout")
    for name, directory in skills.items():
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
        self.local = self.folder / "skills" / "local"
        self.lock_file = self.folder / "lock.json"
        self.read_config()
        self.lock = {}
        if self.lock_file.is_file():
            try:
                self.lock = json.loads(self.lock_file.read_text())
            except ValueError as error:
                sys.exit(f"cannot read {self.lock_file}: {error}")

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
        wanted = {name: self.remote / name for name in self.skills}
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
                "skills it holds to " + str(self.local.relative_to(self.top))
                + ", delete it, and run sync; or link each one there")

    def name_clashes(self):
        return sorted(set(self.skills) & set(self.local_skills()))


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
    dirty = git("status", "--porcelain", cwd=checkout)
    return checkout, None if dirty else git("rev-parse", "HEAD", cwd=checkout)


def check_links_free(target, replaced):
    """Refuse before writing anything when a link's path is taken, unless it is
    one of the paths that are about to be removed."""
    directory = target.top / ".agents" / "skills"
    if not Path(os.path.realpath(directory)).is_relative_to(
            os.path.realpath(target.top)):
        sys.exit(f"{directory} points outside the repository")
    ours = Path(os.path.realpath(target.folder / "skills"))
    taken = [str(link) for link in target.links()
             if (link.is_symlink() or link.exists())
             and Path(os.path.realpath(link.parent)) / link.name not in replaced
             and not Path(os.path.realpath(link)).is_relative_to(ours)]
    if taken:
        sys.exit("already there and not made by sync:\n  " + "\n  ".join(taken)
                 + "\nMove a skill only this repository has to "
                 + f"{target.local}, or delete a copy the shared skill "
                 "replaces, after moving what is specific to this repository "
                 f"to {target.folder}/skills/extensions/")


def write_links(target):
    directory = target.top / ".agents" / "skills"
    directory.mkdir(parents=True, exist_ok=True)
    real_directory = Path(os.path.realpath(directory))
    ours = Path(os.path.realpath(target.folder / "skills"))
    wanted = target.links()
    for entry in directory.iterdir():
        if (entry.is_symlink() and entry not in wanted
                and Path(os.path.realpath(entry)).is_relative_to(ours)):
            entry.unlink()
            print(f"unlinked {entry.relative_to(target.top)}")
    for link, skill in wanted.items():
        if points_at(link, skill):
            continue
        if link.is_symlink():
            link.unlink()
        link.symlink_to(os.path.relpath(os.path.realpath(skill),
                                        real_directory))
        print(f"linked {link.relative_to(target.top)}")
    claude = target.top / ".claude" / "skills"
    if not claude.exists() and not claude.is_symlink():
        claude.parent.mkdir(exist_ok=True)
        claude.symlink_to("../.agents/skills")
        print("linked .claude/skills")


def cmd_sync(args):
    return sync(Target(args.repo), args)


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
        available = shared_skills(checkout)
        missing = [name for name in target.skills if name not in available]
        if missing:
            sys.exit("helen has no skill named " + ", ".join(missing)
                     + (f" at {commit[:12]}, the commit in lock.json. --update "
                        "takes the newest commit, for every skill"
                        if not args.source_dir and not args.update
                        and target.lock.get("commit") else ""))
        for name in target.skills:
            for path in available[name].rglob("*"):
                if path.is_symlink():
                    sys.exit(f"helen's {name} holds a symlink: {path.name}")
        prepare()
        if target.remote.exists():
            shutil.rmtree(target.remote)
        for name in target.skills:
            shutil.copytree(available[name], target.remote / name,
                            ignore=shutil.ignore_patterns(CACHE))
        shutil.copyfile(checkout / "scripts" / "helen.py",
                        target.folder / "helen.py")
    target.lock_file.write_text(json.dumps(
        {"commit": commit, "files": target.written_files()}, indent=2) + "\n")
    write_links(target)
    print(f"synced {len(target.skills)} skill(s) from "
          + (f"helen {commit[:12]}" if commit else "uncommitted edits"))
    if target.unseen():
        print(f"left to do: {target.unseen()}")
    return 0


# ---- add ---------------------------------------------------------------

SKILLS_LIST = re.compile(r"^skills[ \t]*=[ \t]*\[([^\]]*)\]", re.M)
LIST_ITEM = re.compile(r"\"[^\"\n]*\"|'[^'\n]*'")


def with_skill(text, name):
    """The text of a config.toml with one more skill in its list, and every
    other character as it was. None when that cannot be done safely."""
    listed = SKILLS_LIST.search(text)
    if not listed:
        return None
    items = list(LIST_ITEM.finditer(text, listed.start(1), listed.end(1)))
    names = [item[0][1:-1] for item in items]
    if not items:
        position, added = listed.start(1), f'"{name}"'
    else:
        later = [item for item in items if item[0][1:-1] > name]
        in_front = bool(later) and names == sorted(names)
        beside = later[0] if in_front else items[-1]
        # An item that starts its line gets the new one on a line of its own.
        lead = text[text.rfind("\n", 0, beside.start()) + 1:beside.start()]
        gap = " " if lead.strip() else "\n" + lead
        position = beside.start() if in_front else beside.end()
        added = f'"{name}",{gap}' if in_front else f',{gap}"{name}"'
        names.insert(names.index(beside[0][1:-1]) if in_front else len(names),
                     name)
    edited = text[:position] + added + text[position:]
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

def cmd_check(args):
    target = Target(args.repo)
    problems = target.edited()
    if not target.lock:
        problems = ["no lock.json; run sync"]
    elif not target.lock.get("commit"):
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
        if path.suffix != ".md" or path.stem not in target.skills:
            problems.append(f"extension of no listed skill: {path.name}")
    for link, skill in target.links().items():
        if not points_at(link, skill):
            problems.append(f"not linked: {link.relative_to(target.top)}")
    if target.unseen():
        problems.append(target.unseen())
    actions = Actions(target)
    if actions.table is not None:
        problems += actions.problems()
    for problem in problems:
        print(problem)
    if not problems:
        print(f"ok: {len(target.skills)} shared, "
              f"{len(target.local_skills())} local")
    return 1 if problems else 0


# ---- actions: where they come from -------------------------------------

WORKFLOWS = ".github/workflows"
ACTIONS_DEFAULTS = {"source": "helen", "ref": "main", "trusted": [],
                    "pins": True, "workflows": []}
REPOSITORY = re.compile(r"[A-Za-z0-9][\w.-]*/[\w.-]+")
COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
# `uses:` with an action on GitHub. One that starts with `./` or `docker://` is
# not one, and neither is a line that is a comment.
USES = re.compile(r"^(?P<start>[ \t]*(?:-[ \t]+)?uses:[ \t]*)(?P<quote>[\"']?)"
                  r"(?P<name>[A-Za-z0-9][\w.-]*/[\w.-]+)(?P<below>(?:/[^\s@\"']+)?)"
                  r"@(?P<ref>[^\s\"'#]+)(?P=quote)[ \t]*(?:#[ \t]*(?P<note>.*))?$",
                  re.M)
OWN_FILE = re.compile(r"^[ \t]*(?:-[ \t]+)?uses:[ \t]*[\"']?\./", re.M)
PLACEHOLDER = re.compile(r"@([a-z][a-z-]*)@")
# A value goes into YAML and into shell text, so it has none of their signs.
USABLE = re.compile(r"[A-Za-z0-9 .:/,*_+-]*")


class Setup:
    """What a source holds: the versions, and the text of each workflow."""

    def __init__(self, origin, pins, workflows, templates):
        self.origin, self.pins = origin, pins
        self.workflows, self.templates = workflows, templates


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


def helen_setup(checkout):
    folder = checkout / "actions"
    if not (folder / "pins.toml").is_file():
        sys.exit("this helen has no actions/; take a newer commit with --update")
    return Setup("helen", read_pins(read_toml(folder / "pins.toml", "pins.toml"),
                                    "pins.toml"),
                 {path.stem: path.read_text()
                  for path in sorted((folder / "workflows").glob("*.yml"))}, True)


def repository_setup(checkout, origin):
    """The workflows of another repository, and the versions that they use."""
    pins, texts = {}, {}
    for path in workflow_files(checkout):
        texts[path.stem] = path.read_text()
        for use in USES.finditer(texts[path.stem]):
            if not COMMIT.fullmatch(use["ref"]):
                continue
            pin = (use["ref"], (use["note"] or "").strip())
            if pins.setdefault(use["name"], pin)[0] != pin[0]:
                sys.exit(f"{origin} uses two versions of {use['name']}, so there "
                         "is not one to take")
    return Setup(origin, pins, texts, False)


def written_setup(target, name):
    """A file in the repository that lists the workflows and versions."""
    path = target.top / name
    table = read_toml(path, name)
    listed = table.get("workflows", {})
    if set(table) - {"workflows", "pins"} or not isinstance(listed, dict) \
            or not isinstance(table.get("pins", {}), dict):
        sys.exit(f"{name} takes only [workflows] and [pins]")
    texts = {}
    for workflow, place in listed.items():
        file = Path(os.path.realpath(path.parent / str(place)))
        if not file.is_relative_to(os.path.realpath(target.top)):
            sys.exit(f"{name}: {place} is outside the repository")
        try:
            texts[workflow] = file.read_text()
        except (OSError, UnicodeDecodeError) as error:
            sys.exit(f"{name}: cannot read {place}: {error}")
    return Setup(name, read_pins(table.get("pins", {}), name), texts, True)


# ---- actions: the text of a workflow -----------------------------------

def split_template(text):
    """(settings, what the workflow is for, the directives and lines, the
    settings that are free text) of a workflow template. Its `#:` lines are for
    this script, and are not written."""
    settings, about, parts, free = {}, "", [], set()
    for line in text.splitlines():
        if not line.startswith("#: "):
            parts.append(("line", line))
            continue
        word = line[3:]
        if word.startswith("about: "):
            about = word[7:]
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


def chosen_settings(name, defaults, given, free):
    if set(given) - set(defaults):
        sys.exit(f"[actions.{name}] takes only " + ", ".join(defaults))
    for key, value in given.items():
        items = value if isinstance(value, list) else [value]
        if type(value) is not type(defaults[key]) or (
                isinstance(value, list)
                and not all(isinstance(item, str) for item in items)):
            sys.exit(f"[actions.{name}] {key} has the wrong type")
        for item in items:
            # Free text goes only where neither YAML nor a shell reads it.
            usable = ("${{" not in item and (item.replace("\n", "").isprintable())
                      if key in free else
                      not isinstance(item, str) or USABLE.fullmatch(item))
            if not usable:
                sys.exit(f"[actions.{name}] {key}: {item!r} cannot be used in a "
                         "workflow")
    chosen = {**defaults, **given}
    for key, value in chosen.items():
        if value in ("", []) and key not in free:
            sys.exit(f"[actions.{name}] has to set `{key}`")
    return chosen


def render(name, text, given):
    """(the workflow, what is left to do on GitHub)"""
    defaults, _, parts, free = split_template(text)
    settings = chosen_settings(name, defaults, given, free)

    def filled(line):
        indent = line[:len(line) - len(line.lstrip())]

        def value_of(match):
            if match[1] not in settings:
                return match[0]
            value = settings[match[1]]
            if match[1] in free:
                first, *others = value.strip().split("\n")
                return "\n".join([first, *(f"{indent}{other}" if other.strip()
                                           else "" for other in others)])
            return value if isinstance(value, str) else json.dumps(value)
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

KEY = re.compile(r"[\"']?([\w.-]+)[\"']?:(?:[ \t]+(.*))?$")
SECRET = re.compile(r"\bsecrets\.(\w+)")
MESSAGE = re.compile(r"::(error|warning|notice)(?: title=(.*?))?::")
COMMAND = re.compile(r"(?:^|[\s(|;&])((?:gh|nix|git|just|curl|npm|cargo|python3?)"
                     r"(?: [a-z][\w-]*){1,2})")
ISSUE_TITLE = re.compile(r"\btitle=\"([^\"$]+)\"")
SHOWN_VALUE = 400
SHOWN_PLACE = 160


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
            found.append((keys, content, item))
            continue
        value = (match[2] or "").strip()
        if value[:1] in ("|", ">"):
            block = []
            while position < len(lines) and (
                    not lines[position].strip() or len(lines[position])
                    - len(lines[position].lstrip()) > indent):
                block.append(lines[position])
                position += 1
            value = "\n".join(block)
        elif value[:1] in ("'", '"') and value.find(value[0], 1) > 0:
            value = value[1:value.find(value[0], 1)]
        else:
            value = re.split(r"(?:^|\s)#", value)[0].strip()
        found.append(([*keys, match[1]], value, item))
        stack.append((indent, match[1]))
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


def major(version):
    match = re.match(r"v?(\d+)(?:\.|$)", version)
    return match[1] if match and len(match[1]) < 4 else None


# ---- actions: one repository -------------------------------------------

class Actions:
    """The [actions] table of a repository, and what sync recorded."""

    def __init__(self, target):
        self.target = target
        self.lock_file = target.folder / "actions-lock.json"
        config = read_toml(target.folder / "config.toml", "config.toml")
        self.table = config.get("actions")
        self.lock = {}
        if self.lock_file.is_file():
            try:
                self.lock = json.loads(self.lock_file.read_text())
            except ValueError as error:
                sys.exit(f"cannot read {self.lock_file}: {error}")

    def read(self):
        table = self.table
        if not isinstance(table, dict):
            sys.exit("config.toml has no [actions] table")
        self.settings = {key: value for key, value in table.items()
                         if isinstance(value, dict)}
        plain = {key: value for key, value in table.items()
                 if key not in self.settings}
        if set(plain) - set(ACTIONS_DEFAULTS):
            sys.exit("[actions] takes only " + ", ".join(ACTIONS_DEFAULTS)
                     + ", and a table for each workflow")
        names = plain.get("workflows", [])
        if not isinstance(names, list) or not all(
                isinstance(name, str) and SKILL_NAME.fullmatch(name)
                for name in names):
            sys.exit("[actions] `workflows` must be a list of workflow names")
        for key, value in plain.items():
            if type(value) is not type(ACTIONS_DEFAULTS[key]) or (
                    isinstance(value, list)
                    and not all(isinstance(item, str) for item in value)):
                sys.exit(f"[actions] {key} has the wrong type")
        for name in set(self.settings) - set(names):
            sys.exit(f"[actions.{name}] is for a workflow that is not listed")
        for key, value in {**ACTIONS_DEFAULTS, **plain}.items():
            setattr(self, key, value)
        if self.source.startswith("-") or self.ref.startswith("-"):
            sys.exit("[actions] source and ref cannot start with -")

    def owner(self):
        url = subprocess.run(["git", "remote", "get-url", "origin"],
                             cwd=self.target.top, capture_output=True, text=True)
        match = re.search(r"github\.com[:/]([\w.-]+)/", url.stdout)
        return match[1].lower() if match else None

    def path(self, name):
        return self.target.top / WORKFLOWS / f"{name}.yml"

    def shown(self, name):
        return f"{WORKFLOWS}/{name}.yml"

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
        if not self.lock:
            return ["[actions] was never synced; run actions sync"]
        self.read()
        found = self.edited()
        if self.lock.get("config") != self.table:
            found.append("[actions] changed since the last sync; run actions sync")
        if not self.lock.get("commit") and not self.source.endswith(".toml"):
            found.append("[actions] was synced from uncommitted edits; land them "
                         "and run actions sync --update")
        if self.pins:
            for path in workflow_files(self.target.top):
                found += self.pin_problems(path)
        return found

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


def load_setup(actions, args, scratch):
    """(what the source holds, its commit or None)"""
    target, source = actions.target, actions.source
    if source.endswith(".toml"):
        if args.source_dir:
            sys.exit("--from is for a source that is a repository")
        return written_setup(target, source), None
    if source != "helen":
        if not REPOSITORY.fullmatch(source):
            sys.exit(f"[actions] source is \"helen\", \"owner/name\" or a .toml "
                     f"file, and not {source!r}")
        if source.split("/")[0].lower() != actions.owner() \
                and source not in actions.trusted:
            sys.exit(f"{source} belongs to another owner, and a workflow can read "
                     "this repository's secrets. Read its workflows, and then "
                     "add it to `trusted` in [actions]")
    if args.source_dir:
        checkout, commit = local_source(args.source_dir)
    else:
        same = actions.lock.get("source") == source
        update = args.update or not same
        checkout, commit = clone(
            target.source if source == "helen" else f"https://github.com/{source}",
            actions.ref if source != "helen" else target.ref,
            None if update else actions.lock.get("commit"), scratch)
    return (helen_setup(checkout) if source == "helen"
            else repository_setup(checkout, source)), commit


class Plan:
    """What sync would write, and what the repository has that would change."""

    def __init__(self, actions, args):
        self.actions = actions
        with tempfile.TemporaryDirectory() as scratch:
            self.setup, self.commit = load_setup(actions, args, scratch)
        self.texts, self.needs = {}, []
        for name in actions.workflows:
            if name not in self.setup.workflows:
                sys.exit(f"{self.setup.origin} has no workflow named {name}"
                         + ("" if args.update or args.source_dir
                            or not actions.lock
                            else ". --update takes its newest commit"))
            self.texts[name], left = workflow_text(name, self.setup, actions)
            self.needs += left
        owned = actions.lock.get("files", {})
        self.replaced = [
            name for name in self.texts if actions.shown(name) not in owned
            and (actions.path(name).exists() or actions.path(name).is_symlink())]
        self.versions = self.version_changes() if actions.pins else []

    def version_changes(self):
        """[(file, action, old version, new version, uses)] in the workflows that
        sync does not write, without the versions that sync set there before."""
        written, known = set(map(self.actions.path, self.texts)), \
            self.actions.lock.get("pins", {})
        counted = {}
        for path in workflow_files(self.actions.target.top):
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
        if not self.replaced and not self.versions:
            return ""
        parts = [[name, digest(self.actions.path(name)), self.texts[name]]
                 for name in self.replaced]
        parts += [[str(path), digest(path), name, new]
                  for path, name, _, new, _ in self.versions]
        return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:10]

    def dependabot(self):
        """What to say when Dependabot changes the same versions."""
        for name in ("dependabot.yml", "dependabot.yaml"):
            path = self.actions.target.top / ".github" / name
            if self.actions.pins and path.is_file() \
                    and "github-actions" in path.read_text():
                return (f"Dependabot changes the versions of actions too (.github/"
                        f"{name}), and `check` fails on its pull requests. Take "
                        "github-actions out of it, or set `pins = false`")
        return ""


def show_comparison(plan, name):
    actions, shown = plan.actions, plan.actions.shown(name)
    old = behaviors(actions.path(name).read_text())
    new = behaviors(plan.texts[name])
    gone = [line for line in old if line not in new]
    print(f"{shown} would be replaced by the one from {plan.setup.origin}")
    print("  only in this repository's:")
    for line in gone or ["(nothing)"]:
        print(f"  - {line}")
    print("  only in the new one:")
    for line in [line for line in new if line not in old] or ["(nothing)"]:
        print(f"  + {line}")
    terms = [path_name for path_name in (f"{name}.yml",)]
    terms += [value for line in gone for kind, _, value in [line.partition(": ")]
              if (kind == "issue title" or kind.endswith(" branch"))
              and "$" not in value]
    listed = subprocess.run(
        ["git", "grep", "-nIF", *(word for term in terms for word in ("-e", term)),
         "--", ".", f":(exclude){shown}",
         f":(exclude){actions.target.folder.relative_to(actions.target.top)}"],
        cwd=actions.target.top, capture_output=True, text=True, errors="replace")
    places = listed.stdout.splitlines()
    if places:
        print("  named in, so read whether it stays true:")
        for place in places:
            print(f"    {place[:SHOWN_PLACE]}")


def cmd_actions_compare(args):
    actions = Actions(Target(args.repo))
    actions.read()
    plan = Plan(actions, args)
    for name in plan.replaced:
        show_comparison(plan, name)
    for path, name, old, new, count in plan.versions:
        jump = ", another major version" if None not in (major(old), major(new)) \
            and major(old) != major(new) else ""
        print(f"{path.relative_to(actions.target.top)}: {name} {old} -> {new}{jump}"
              + (f" ({count} uses)" if count > 1 else ""))
    if plan.dependabot():
        print(plan.dependabot())
    if plan.key():
        print("\nRead the old workflow too: this reads its text and does not know "
              "all of it.\nA setting can keep a behavior (`actions list` has them). "
              "To go on, run actions sync\nwith the same options and --seen "
              + plan.key())
    else:
        print("nothing that this repository has changes")
    return 0


def cmd_actions_sync(args):
    target = Target(args.repo)
    actions = Actions(target)
    actions.read()
    edits = actions.edited()
    if edits and not args.force:
        sys.exit("refusing to overwrite:\n  " + "\n  ".join(edits)
                 + "\nPut the change in the source or in [actions], then run "
                 "actions sync with --force")
    plan = Plan(actions, args)
    setup, commit, texts, needs = plan.setup, plan.commit, plan.texts, plan.needs
    if plan.key() and args.seen != plan.key():
        sys.exit("this changes what this repository has: "
                 + ", ".join(dict.fromkeys(
                     [*map(actions.shown, plan.replaced),
                      *(str(path.relative_to(target.top))
                        for path, *_ in plan.versions)]))
                 + "\nRun actions compare with the same options, read it, and pass "
                 "the key that it prints with --seen")
    for name in plan.replaced:
        if not_in_git(actions.path(name)):
            sys.exit(f"refusing to replace {actions.shown(name)}: the last commit "
                     "does not hold it as it is")
    # Nothing is refused from here on.
    owned = set(actions.lock.get("files", {}))
    for shown in sorted(owned - {actions.shown(name) for name in texts}):
        (target.top / shown).unlink(missing_ok=True)
        print(f"removed {shown}, which is not listed any more")
    for name, text in texts.items():
        path = actions.path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.is_file() or path.read_text() != text:
            path.write_text(text)
            print(f"wrote {actions.shown(name)}")
        if name in plan.replaced:
            print(f"  to read the old one, run git show HEAD:{actions.shown(name)}")
    if actions.pins:
        pin_own_workflows(target, set(map(actions.path, texts)), setup.pins)
    actions.lock_file.write_text(json.dumps({
        "source": actions.source, "commit": commit, "config": actions.table,
        "pins": setup.pins,
        "files": {actions.shown(name): digest(actions.path(name))
                  for name in sorted(texts)}}, indent=2) + "\n")
    print(f"synced {len(texts)} workflow(s) from {setup.origin}"
          + (f" {commit[:12]}" if commit else ""))
    for need in [*needs, *filter(None, [plan.dependabot()])]:
        print(f"left to do: {need}")
    return 0


def workflow_text(name, setup, actions):
    """(what to write, what is left to do on GitHub)"""
    given = actions.settings.get(name, {})
    if setup.templates:
        text, needs = render(name, setup.workflows[name], given)
    elif given:
        sys.exit(f"{name} is a copy from {setup.origin}, which takes no settings")
    else:
        text, needs = setup.workflows[name], []
        if OWN_FILE.search(text):
            sys.exit(f"{setup.origin}'s {name} uses a file of its own repository, "
                     "which is not copied")
    text, _ = pinned(text, setup.pins)
    loose = loose_uses(text)
    if loose:
        sys.exit(f"{name}: {loose[0][1]} is not pinned to a commit in "
                 f"{setup.origin}")
    return (f"# Written by `helen.py actions sync` from {setup.origin}, by [actions] "
            "in helen's\n# config.toml. Change it there: `helen.py check` fails on "
            "an edit here.\n" + text), needs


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


def cmd_actions_check(args):
    actions = Actions(Target(args.repo))
    actions.read()
    problems = actions.problems()
    for problem in problems:
        print(problem)
    if not problems:
        print(f"ok: {len(actions.workflows)} workflow(s) from {actions.source}")
    return 1 if problems else 0


def cmd_actions_list(_args):
    setup = helen_setup(Path(__file__).resolve().parent.parent)
    for name, text in setup.workflows.items():
        settings, about, _, free = split_template(text)
        print(f"{name}\n  {about}")
        for key, value in settings.items():
            print(f"    {key} = {json.dumps(value)}"
                  + ("  (has to be set)" if value in ("", [])
                     and key not in free else ""))
    print("versions")
    for name, (_, version) in setup.pins.items():
        print(f"  {name} {version}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="helen.py",
                                     description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="list this checkout's skills")
    listing.set_defaults(run=cmd_list)
    adding = commands.add_parser(
        "add", help="list one more skill, remove the old copy, and sync")
    adding.add_argument("skill", help="the name of one of helen's skills")
    adding.set_defaults(run=cmd_add, force=False)
    syncing = commands.add_parser("sync", help="copy the configured skills in")
    syncing.add_argument("--force", action="store_true",
                         help="overwrite edited copies")
    syncing.set_defaults(run=cmd_sync)
    for command in (adding, syncing):
        command.add_argument("--repo", default=".",
                             help="the repository to write to")
        command.add_argument("--update", action="store_true",
                             help="move to the commit `ref` names now")
        command.add_argument("--from", dest="source_dir", metavar="DIR",
                             help="copy from this local helen checkout")
    check = commands.add_parser("check", help="check the copies and links")
    check.add_argument("--repo", default=".", help="the repository to check")
    check.set_defaults(run=cmd_check)
    acting = commands.add_parser(
        "actions", help="the same for GitHub Actions workflows")
    parts = acting.add_subparsers(dest="part", required=True)
    parts.add_parser("list", help="list this checkout's workflows and versions"
                     ).set_defaults(run=cmd_actions_list)
    comparing = parts.add_parser(
        "compare", help="say what sync would change in what is there")
    comparing.set_defaults(run=cmd_actions_compare)
    writing = parts.add_parser("sync", help="write the configured workflows")
    for command in (comparing, writing):
        command.add_argument("--repo", default=".", help="the repository")
        command.add_argument("--update", action="store_true",
                             help="move to the newest commit of the source")
        command.add_argument("--from", dest="source_dir", metavar="DIR",
                             help="take them from this checkout of the source")
    writing.add_argument("--force", action="store_true",
                         help="overwrite edited workflows that sync wrote")
    writing.add_argument("--seen", metavar="KEY",
                         help="the key that compare printed")
    writing.set_defaults(run=cmd_actions_sync)
    checking = parts.add_parser("check", help="check the workflows")
    checking.add_argument("--repo", default=".", help="the repository to check")
    checking.set_defaults(run=cmd_actions_check)
    args = parser.parse_args(argv)
    for name in list(os.environ):
        # A git hook exports these, and they would redirect every git call.
        if name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                    "GIT_COMMON_DIR", "GIT_PREFIX"):
            del os.environ[name]
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
