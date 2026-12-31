#!/usr/bin/env python3
"""Find newer versions of the actions in managed-files/actions/pins.toml, and check them against the
security advisories on GitHub.

  update_pins.py routine  [--days N] [--write] [--pins FILE]
  update_pins.py review   [--days N] [--write] [--pins FILE]
  update_pins.py security [--write] [--also OWNER/REPO]... [--pins FILE]
  update_pins.py own      [--write] [--workflows DIR] [--pins FILE]

`routine` takes the newest release with the same major version that GitHub published at
least N days ago (10 by default), so that there is time for somebody to find a problem.

`review` is for a person to read first. It takes the newest release of another major
version. For an action that is pinned to a day of its main branch, it takes the commit
of the newest pull request that was merged there. The N days hold for both.

`security` does not wait. For a pin that an advisory affects, it takes the first release
that no advisory affects. With --also it reads the workflows of a repository too, and
names what is affected there. It does not change them. It looks up one advisory that is
known first, because a lookup that is broken finds nothing too.

`own` compares helen's own workflows, in .github/workflows, with the pins, and asks GitHub
nothing. The other three change only the file with the pins, because a token needs one
more permission to push a change to a workflow. So a person runs `own --write`, which sets
the versions in the workflows.

Each one prints what it would change, and changes the file with --write. The age of a
version is the time that GitHub recorded, and not the date in a commit. A version is
taken only when its commit is on the main branch of the action. A draft, a prerelease,
and a release that an advisory affects are not taken.

The exit status is 1 when something needs a person: a tag that is not at the pinned
commit any more, an action that cannot be read, an advisory that no release fixes, or a
workflow of helen that is not at the pinned version.
What can be changed is changed all the same. It reads GitHub through `gh api`.
"""
import argparse
import base64
import json
import re
import subprocess
import sys
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path

HELEN = Path(__file__).resolve().parent.parent
PINS = HELEN / "managed-files/actions/pins.toml"
WORKFLOWS = HELEN / ".github/workflows"
# An advisory that is known. When it cannot be found, an empty answer says nothing.
KNOWN = ("tj-actions/changed-files", "v45.0.7")
RELEASE = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")
DAY = re.compile(r"\d{4}-\d\d-\d\d")
BOUND = re.compile(r"(>=|<=|>|<|=)\s*v?(\d+(?:\.\d+)*)")
USES = re.compile(r"^[ \t]*(?:-[ \t]+)?uses:[ \t]*[\"']?([\w.-]+/[\w.-]+)[^\s@]*@"
                  r"([^\s\"'#]+)[\"']?[ \t]*(?:#[ \t]*(\S+))?", re.M)


# One `uses:` line with a commit, a tag or a branch, in parts, so that the version can be
# replaced.
OWN_USE = re.compile(r"^([ \t]*(?:-[ \t]+)?uses:[ \t]*[\"']?)([\w.-]+/[\w.-]+)([^\s@]*@)"
                     r"[^\s\"'#]+([\"']?)[ \t]*(?:#.*)?$", re.M)


class Problem(Exception):
    """What a person has to look at."""


def api(path):
    result = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if result.returncode:
        reason = (result.stderr.strip() or "gh failed").splitlines()[-1]
        raise Problem(f"cannot read {path}: {reason}")
    return json.loads(result.stdout)


def numbers(version):
    """(1, 2, 3) for v1.2.3, or None for a version of another kind."""
    match = RELEASE.fullmatch(version)
    return tuple(map(int, match.groups())) if match else None


def moment(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def inside(version, affected):
    """Whether a version is in a range such as `>= 1.0, < 1.3.0`."""
    for part in affected.split(","):
        bound = BOUND.fullmatch(part.strip())
        if not bound:
            raise Problem(f"cannot read the range {affected!r} of an advisory")
        limit = tuple(map(int, bound[2].split(".")))
        limit += (0,) * (3 - len(limit))
        if not {">=": version >= limit, "<=": version <= limit, ">": version > limit,
                "<": version < limit, "=": version == limit}[bound[1]]:
            return False
    return True


class Action:
    """One action, with what GitHub says about it."""

    def __init__(self, name):
        self.name, self._advisories = name, None

    def branch(self):
        return api(f"repos/{self.name}")["default_branch"]

    def commit_of(self, version):
        return api(f"repos/{self.name}/commits/{version}")["sha"]

    def compared(self, base, commit):
        return api(f"repos/{self.name}/compare/{base}...{commit}")["status"]

    def releases(self):
        """[(numbers, tag, when GitHub published it)], the newest version first."""
        found = [(numbers(entry["tag_name"]), entry["tag_name"],
                  moment(entry["published_at"]))
                 for entry in api(f"repos/{self.name}/releases?per_page=100")
                 if not entry["draft"] and not entry["prerelease"]
                 and numbers(entry["tag_name"])]
        return sorted(found, reverse=True)

    def advisories(self):
        """[(link, when it was published, the ranges for this action)]"""
        if self._advisories is None:
            self._advisories = [
                (entry["html_url"], moment(entry["published_at"]), ranges)
                for entry in api("advisories?ecosystem=actions&affects="
                                 f"{self.name}&per_page=100")
                if not entry.get("withdrawn_at") and (ranges := [
                    found["vulnerable_version_range"] or ""
                    for found in entry["vulnerabilities"]
                    if found["package"]["name"].lower() == self.name.lower()])]
        return self._advisories

    def affected(self, version):
        """The links of the advisories that name a version. For a day of the main
        branch it is each advisory since then, because a day is in no range."""
        parts = numbers(version)
        if parts:
            return [link for link, _, ranges in self.advisories()
                    if any(inside(parts, one) for one in ranges)]
        if DAY.fullmatch(version):
            since = moment(version + "T00:00:00Z")
            return [link for link, published, _ in self.advisories()
                    if published >= since]
        raise Problem(f"{self.name}: cannot tell which version {version!r} is")

    def checked(self, version):
        """The commit of a release, when it is on the main branch."""
        commit = self.commit_of(version)
        if self.compared(self.branch(), commit) not in ("behind", "identical"):
            raise Problem(f"{self.name}: {version} is not on the main branch")
        return commit


def newer_release(action, version, cutoff, major):
    """(version, commit) of the release to take, or None. `major` is whether it is one
    of another major version."""
    now = numbers(version)
    for parts, tag, published in action.releases():
        if parts > now and published <= cutoff and (parts[0] != now[0]) == major \
                and not action.affected(tag):
            return tag, action.checked(tag)
    return None


def newer_merge(action, commit, cutoff):
    """(day, commit) of the newest pull request merged before the cutoff, or None."""
    branch = action.branch()
    merged = sorted(((moment(entry["merged_at"]), entry["merge_commit_sha"])
                     for entry in api(f"repos/{action.name}/pulls?state=closed"
                                      f"&base={branch}&sort=updated&direction=desc"
                                      "&per_page=100") if entry["merged_at"]),
                    reverse=True)
    for when, found in merged:
        if when > cutoff:
            continue
        if action.compared(branch, found) not in ("behind", "identical"):
            continue
        if found != commit and action.compared(commit, found) == "ahead":
            return when.date().isoformat(), found
        return None
    return None


def fix(action, version):
    """(version, commit) of the first release after this one that no advisory names."""
    now = numbers(version)
    for parts, tag, _ in reversed(action.releases() if now else []):
        if parts > now and not action.affected(tag):
            return tag, action.checked(tag)
    raise Problem(f"{action.name} {version} is affected, and no release fixes it yet: "
                  + ", ".join(action.affected(version)))


def look(lane, name, pin, cutoff):
    """((version, commit) to change a pin to, or None; why)"""
    action, version = Action(name), pin["version"]
    if numbers(version) and action.commit_of(version) != pin["commit"]:
        raise Problem(f"{name}: the tag {version} is not at the pinned commit any more")
    if lane == "security":
        links = action.affected(version)
        return (fix(action, version), " ".join(links)) if links else (None, "")
    if numbers(version):
        return newer_release(action, version, cutoff, lane == "review"), ""
    if lane == "review":
        return newer_merge(action, pin["commit"], cutoff), ""
    return None, ""


def with_pin(text, name, version, commit):
    """The pins file with another version of one action, and all else as it is."""
    start = text.index(f'["{name}"]')
    end = text.find("\n[", start)
    end = len(text) if end < 0 else end
    table = re.sub(r'(?m)^commit = ".*"$', f'commit = "{commit}"', text[start:end])
    table = re.sub(r'(?m)^version = ".*"$', f'version = "{version}"', table)
    return text[:start] + table + text[end:]


def elsewhere(repository):
    """The problems of the actions in another repository's workflows."""
    found = {}
    folder = "contents/.github/workflows"
    for entry in api(f"repos/{repository}/{folder}"):
        if entry["name"].endswith((".yml", ".yaml")):
            text = base64.b64decode(
                api(f"repos/{repository}/{folder}/{entry['name']}")["content"]).decode()
            for name, ref, note in USES.findall(text):
                version = next((one for one in (note, ref)
                                if numbers(one) or DAY.fullmatch(one)), None)
                if version:
                    found.setdefault((name, version), []).append(entry["name"])
    problems = []
    for (name, version), files in sorted(found.items()):
        try:
            links = Action(name).affected(version)
        except Problem as problem:
            problems.append(f"{repository}: {problem}")
            continue
        if links:
            problems.append(f"{repository}: {name} {version} in "
                            f"{', '.join(sorted(set(files)))} is affected: "
                            + " ".join(links))
    return problems


def set_own(folder, pins, write):
    """([what a person has to do], how many workflows have another version than the pins).
    With `write` it sets the versions, and nothing is left to do."""
    def at_pin(use):
        start, name, below, quote = use.groups()
        if name not in pins:
            return use[0]
        commit, version = pins[name]["commit"], pins[name]["version"]
        return f"{start}{name}{below}{commit}{quote} # {version}"

    problems, count = [], 0
    for path in sorted(folder.glob("*.y*ml")):
        old = path.read_text()
        new = OWN_USE.sub(at_pin, old)
        for name in dict.fromkeys(use[2] for use in OWN_USE.finditer(old)
                                  if at_pin(use) != use[0]):
            print(f"{path.name}: {name} is not at {pins[name]['version']}")
        count += new != old
        if new != old and write:
            path.write_text(new)
        elif new != old:
            problems.append(f"{path.name} does not have the pinned versions. Run "
                            "scripts/update_pins.py own --write, and commit it")
    return problems, count


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("lane", choices=("routine", "review", "security", "own"))
    parser.add_argument("--days", type=int, default=10,
                        help="how old a version has to be (not for security)")
    parser.add_argument("--write", action="store_true", help="change the file")
    parser.add_argument("--also", action="append", default=[], metavar="OWNER/REPO",
                        help="with security, read the workflows of this one too")
    parser.add_argument("--pins", type=Path, default=PINS, help="the file")
    parser.add_argument("--workflows", type=Path, default=WORKFLOWS, metavar="DIR",
                        help="with own, the workflows")
    args = parser.parse_args()
    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    text, problems, changes = args.pins.read_text(), [], 0
    pins = tomllib.loads(text)
    if args.lane == "own":
        problems, changes = set_own(args.workflows, pins, args.write)
        pins = {}
    for name, pin in pins.items():
        try:
            change, why = look(args.lane, name, pin, cutoff)
        except Problem as problem:
            message = str(problem)
            problems.append(message if message.startswith(name)
                            else f"{name}: {message}")
            continue
        if change:
            changes += 1
            print(f"{name} {pin['version']} -> {change[0]}  {why}".rstrip())
            text = with_pin(text, name, *change)
    if args.lane == "security":
        try:
            if not Action(KNOWN[0]).affected(KNOWN[1]):
                problems.append(f"the advisories do not name {' '.join(KNOWN)}, so this "
                                "found nothing that can be trusted")
        except Problem as problem:
            problems.append(str(problem))
        for repository in args.also:
            try:
                problems += elsewhere(repository)
            except Problem as problem:
                problems.append(f"{repository}: {problem}")
    if changes and args.write:
        args.pins.write_text(text)
    if not changes:
        print("nothing to change")
    for problem in problems:
        print(f"for a person: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
