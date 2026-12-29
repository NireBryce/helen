#!/usr/bin/env python3
"""Compare the answers of git-guard with those of the version that a branch started from.

  compare_guards.py [--base REF] [--count N] [--seed N] [--show N]

A review finds a mistake in one command, and the tests have the commands that somebody thought
of. This script writes many commands from parts: options, wrappers such as `bash -c`, lines that
go on after a backslash, and texts that only mention git. Both versions of the guard answer each
one, in a repository with a changed file and in one without. The script never runs a command.

An answer is weaker in two cases:

  - It allows more: a deny became an ask, or an ask became no answer.
  - It asks, and does not give a reason that the old one gave. A person sees only the reason.

The script fails when an answer is weaker. When that is on purpose, such as for a question that
nobody needs, write a line in the message of a commit on the branch, after you have read the
commands that the script prints:

  Guard-weaker: <why it is right>

The script then prints the commands and succeeds. The line counts only for that branch.

Answers that are stricter do not fail, because a new rule needs them. The script prints how many
there are, and examples. Read them, because a question that nobody needs costs attention.

The base is `origin/experimental` without the option, and in CI the branch that the pull request
goes to. The same seed gives the same commands.

Exit status: 0 when no answer is weaker or the branch says why, 1 when one is, 2 on wrong use.
"""
import argparse
import importlib.util
import json
import os
import random
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = "hooks/git-guard"
SETTINGS = {"trunks": "main experimental", "message-commands": ["just agent commit"]}
BATCH = 250
RANK = {"": 0, "ask": 1, "deny": 2}
# Long enough to tell the reasons of the guard apart, and without the names in them.
REASON_START = 30
DELIBERATE = re.compile(r"^Guard-weaker: *(\S.*)$", re.M)


def load(path, name=None):
    specification = importlib.util.spec_from_file_location(
        name or path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(specification)
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        specification.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


# ---- the commands --------------------------------------------------------

SUBCOMMANDS = (
    "reset --hard", "checkout .", "checkout -f main", "checkout -- f", "clean -f", "restore f",
    "rm -f f", "mv -f f g", "push --force", "push --force-with-lease", "push origin --delete x",
    "branch -D x", "stash drop", "update-ref -d refs/heads/x", "worktree remove --force x",
    "remote set-url origin x:y", "remote update", "remote -v", "submodule foreach", "status",
    "log --oneline")
# `{dirty}` and `{clean}` are the paths of the two repositories.
OPTIONS = ("-C . ", "-C {dirty} ", "-C {clean} ", "-C 'my repo' ", "-C '/srv/my repo' ",
           "-c a.b=c ", '-c "a.b=c d" ', "--git-dir . ", "--git-dir={dirty}/.git ",
           "--work-tree {clean} ", "--namespace n ", "--bare ")
MENTIONS = ('git commit -m "docs: x; git remote set-url y $name"',
            'git commit -m "a\ngit reset --hard" -- *.md',
            'git log --grep "(git remote set-url)" -- *.md',
            'git --git-dir="{dirty}/.git" remote set-url origin "$url"')
RUN_BY_GIT = ("git submodule foreach '%s'", "git -C . submodule foreach '%s'",
              "git rebase --exec '%s' main", "git -c alias.z='!%s' z",
              "git -c core.sshCommand='%s' remote update")
OTHERS = ("cd {dirty}", "cd {clean}", "echo a", "make a", "rm -rf build", "rm -f x",
          "mv -f a b", "# the git url")
JOINTS = ("\n", " && ", " || ", "; ", " | ", " \\\n  && ", " \\\n  || ", " \\\n ; ", " \\\n",
          "\\\\\n")
WRAPPERS = ("%s", "%s", "bash -c '%s'", 'bash -c "%s"', "bash <<EOF\n%s\nEOF",
            "python3 -c '%s'", "sudo %s", "xargs %s")


def git_command(choose):
    if choose.random() < 0.1:
        return choose.choice(MENTIONS)
    option = choose.choice(OPTIONS) if choose.random() < 0.6 else ""
    command = f"git {option}{choose.choice(SUBCOMMANDS)}"
    if choose.random() < 0.25:
        # One of the spaces becomes the end of a line.
        spaces = [match.start() for match in re.finditer(" ", command)]
        place = choose.choice(spaces)
        command = (command[:place] + choose.choice([" \\\n ", " \\\\\n"]) + command[place + 1:])
    if choose.random() < 0.12:
        command = choose.choice(RUN_BY_GIT).replace("%s", command)
    if choose.random() < 0.3:
        command = choose.choice(["GIT_DIR={dirty}/.git ", "A=1 "]) + command
    return command


def write_command(choose):
    """One call of the shell, with up to three commands."""
    parts = [git_command(choose) if choose.random() < 0.65 else choose.choice(OTHERS)
             for _ in range(choose.randint(1, 3))]
    line = parts[0]
    for part in parts[1:]:
        line += choose.choice(JOINTS) + part
    return choose.choice(WRAPPERS).replace("%s", line)


def commands(seed):
    """[(a command, "dirty" or "clean")] of one batch."""
    choose = random.Random(seed)
    return [(write_command(choose), choose.choice(["dirty", "clean"])) for _ in range(BATCH)]


# ---- the answers ---------------------------------------------------------

def answers(job):
    """[(decision or "", reason)] of one version of the guard to a batch. Each version has
    processes of its own, because its helpers have the same names as those of the other."""
    hooks, seed, places = job
    if sys.path[0] != hooks:
        sys.path.insert(0, hooks)
    guard = sys.modules.get("guard_that_answers")
    if guard is None:
        guard = sys.modules["guard_that_answers"] = load(
            Path(hooks) / "git_guard.py", "guard_that_answers")
    found = []
    for command, state in commands(seed):
        for name, place in places.items():
            command = command.replace("{%s}" % name, place)
        answer = guard.decide({"tool_name": "Bash", "tool_input": {"command": command},
                               "cwd": places[state]}) or {}
        given = answer.get("hookSpecificOutput", {})
        found.append((given.get("permissionDecision", ""),
                      given.get("permissionDecisionReason", "")))
    return found


def is_weaker(old, new):
    if RANK[new[0]] != RANK[old[0]]:
        return RANK[new[0]] < RANK[old[0]]
    return old[0] == "ask" and any(part[:REASON_START] not in new[1]
                                   for part in old[1].split("\n\nAlso: "))


def make_repository(folder, changed):
    folder.mkdir()
    for name in ("f", "g"):
        (folder / name).write_text("a\n")
    environment = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    for words in (["init", "-q", "-b", "main"], ["add", "."],
                  ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm",
                   "x"]):
        subprocess.run(["git", *words], cwd=folder, env=environment, check=True,
                       capture_output=True)
    if changed:
        (folder / "f").write_text("b\n")


def compare(old, new, count, seed=0):
    """{"weaker" or "stricter": [(command, state, old answer, new answer)]} for the filled-in
    hooks in two folders."""
    found = {"weaker": [], "stricter": []}
    seeds = [f"{seed}-{number}" for number in range(-(-count // BATCH))]
    workers = max(1, (os.cpu_count() or 2) // 2)
    with tempfile.TemporaryDirectory(prefix="compare-guards-") as scratch:
        places = {"dirty": f"{scratch}/dirty", "clean": f"{scratch}/clean"}
        for name, place in places.items():
            make_repository(Path(place), name == "dirty")
        with ProcessPoolExecutor(workers) as first, ProcessPoolExecutor(workers) as second:
            jobs = [pool.map(answers, [(str(hooks), one, places) for one in seeds])
                    for pool, hooks in ((first, old), (second, new))]
            for one, *batches in zip(seeds, *jobs):
                for (command, state), before, after in zip(commands(one), *batches):
                    if is_weaker(before, after):
                        found["weaker"].append((command, state, before, after))
                    elif RANK[after[0]] > RANK[before[0]]:
                        found["stricter"].append((command, state, before, after))
    return found


# ---- the two versions ----------------------------------------------------

def git(repo, *words):
    done = subprocess.run(["git", *words], cwd=repo, capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"git {' '.join(words)} failed:\n{done.stderr.strip()}")
    return done.stdout


def fill_in(texts, folder):
    """Write the scripts of the hook as `helen.py hooks sync` does, with their settings."""
    helen = load(ROOT / "scripts/helen.py")
    folder.mkdir()
    for name, text in texts.items():
        known = helen.split_template(text)[0]
        filled, _ = helen.render("hooks.git-guard", text, {
            key: value for key, value in SETTINGS.items() if key in known})
        (folder / name).write_text(filled)
    return folder


def scripts_at(repo, commit):
    names = git(repo, "ls-tree", "--name-only", f"{commit}:{HOOK}").split()
    return {name: git(repo, "show", f"{commit}:{HOOK}/{name}")
            for name in names if name.endswith(".py")}


def scripts_here(repo):
    return {path.name: path.read_text() for path in sorted((repo / HOOK).glob("*.py"))}


def deliberate(repo, base):
    """What the commits of the branch say about weaker answers."""
    return DELIBERATE.findall(git(repo, "log", "--no-show-signature", "--format=%B",
                                  f"{base}..HEAD"))


def show(title, rows, most):
    print(f"{title}: {len(rows)}")
    # The shortest ones are the easiest to understand.
    for command, state, before, after in sorted(rows, key=lambda row: len(row[0]))[:most]:
        print(f"  {json.dumps(command)}\n    in a {state} repository")
        for name, (decision, reason) in (("before", before), ("now", after)):
            print(f"    {name + ':':8}{decision or 'no answer':10}{reason[:90]!r}")


def main():
    parser = argparse.ArgumentParser(prog="compare_guards.py",
                                     description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", metavar="REF", default="origin/experimental",
                        help="the branch to compare with (default: origin/experimental)")
    parser.add_argument("--count", type=int, default=20000, help="how many commands")
    parser.add_argument("--seed", type=int, default=0, help="for other commands")
    parser.add_argument("--show", type=int, default=5, help="how many examples to print")
    args = parser.parse_args()
    base = load(ROOT / "checks/skill-stamps.py").find_base(ROOT, args.base)
    old, new = scripts_at(ROOT, base), scripts_here(ROOT)
    if old == new:
        print("git-guard is the same as in the base")
        return 0
    with tempfile.TemporaryDirectory(prefix="guards-") as scratch:
        found = compare(fill_in(old, Path(scratch) / "old"), fill_in(new, Path(scratch) / "new"),
                        args.count, args.seed)
    show("stricter", found["stricter"], args.show)
    show("weaker", found["weaker"], args.show)
    if not found["weaker"]:
        return 0
    reasons = deliberate(ROOT, base)
    for reason in reasons:
        print(f"on purpose: {reason}")
    if not reasons:
        print("Correct the guard. If each weaker answer is right, say why in a commit message, "
              "in a line\nthat starts with `Guard-weaker: `. The text at the top of this script "
              "has the rules")
    return 0 if reasons else 1


if __name__ == "__main__":
    sys.exit(main())
