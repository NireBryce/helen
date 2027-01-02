#!/usr/bin/env python3
"""Compare the answers of git-guard with those of the version that a branch started from.

  compare_guards.py [--base REF] [--count N] [--seed N] [--show N]

A review finds a mistake only in a command that the reviewer looks at, and the tests have only
the commands that somebody thought of. This script writes many commands. It starts with each
subcommand in each wrapper, such as
`bash -c`. Then it puts commands together by chance, from options, wrappers, lines that go on
after a backslash, and texts that only mention git. Both versions of the guard answer each one,
in a repository with something to lose and in one without, and also for a program that does not
wait for a person when a hook asks. The script never runs a command.

An answer is weaker in two cases:

  - It allows more: a deny became an ask, or an ask became no answer.
  - It asks, and does not give a reason that the old one gave. A person sees only the reason.

The script fails when an answer is weaker. When that is on purpose, such as for a question that
nobody needs, write a line in the message of a commit on the branch, after you have read the
commands that the script prints:

  Guard-weaker: <key> <why it is right>

The script prints the key. It stands for exactly these weaker answers, so another change of the
guard that makes more of them weaker needs a new line. The line counts only for that branch, and
only without --count and --seed, because these give other commands.

Answers that are stricter do not fail, because a new rule needs them. The script prints how many
there are, and examples. Read them, because a question that nobody needs costs attention.

The script compares the Python files, which decide. `tests/test_git_guard.py` runs the shell script
that starts them.

The base is `origin/experimental` without the option, and in CI the branch that the pull request
goes to. The same seed gives the same commands.

Exit status: 0 when no answer is weaker or the branch says why, 1 when one is, 2 on wrong use.
"""
import argparse
import hashlib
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
HOOK = "managed-files/hooks/git-guard"
HOOK_BEFORE = "hooks/git-guard"     # where a base from before 0.3.0 has it
SETTINGS = {"trunks": "main experimental", "message-commands": ["just agent commit"]}
BATCH = 250
SIMPLE = "simple-"
RANK = {"": 0, "ask": 1, "deny": 2}
# This many characters of a reason tell the reasons of the guard apart, and end before the
# names in them.
REASON_START = 30
DELIBERATE = re.compile(r"^Guard-weaker: *([0-9a-f]{10}) +(\S.*)$", re.M)
# The folders have no name that the guard could take for a word of git, such as `clean`.
FOLDERS = {"dirty": "one", "clean": "two", "spaced": "my three"}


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

# Each rule of the guard needs a command here. tests/test_compare_guards.py fails for a reason
# that no command causes.
SUBCOMMANDS = (
    "reset --hard", "reset --hard HEAD~1", "reset --hard x", "reset --merge", "checkout .",
    "checkout -f main", "checkout -f x", "checkout -- f", "checkout HEAD f", "checkout x -- f",
    "checkout x -- new", "checkout -- 'my file'", "checkout -- + f", "checkout --theirs f",
    "checkout --pathspec-from-file=list",    "checkout -B x", "checkout -Bx", "switch -Cx",
    "switch --force-create=x", "update-ref --stdin",
    "worktree add -B x ../w", "checkout-index -f -a", "switch -C x", "switch -f main",
    "switch --discard-changes main", "switch --force-create x", "clean -f", "clean -fd", "clean -fdx",
    "clean -fx ignored", "clean -fX", "clean -fd -e a", "restore f",
    "restore .", "restore --worktree f", "restore --staged f",
    "restore -SW f", "restore --source x f", "restore --pathspec-from-file=list", "rm -f f", "mv -f f g",
    "read-tree -u HEAD~1", "read-tree --reset -u x", "push --force", "push -f",
    "push origin +main", "push --force-with-lease", "push origin --delete x", "push origin :x",
    "push origin --delete main", "push --del origin x",
    "push --mirror", "push --prune", "branch -D x", "branch -d -f x", "branch -f x",
    "branch -M x", "branch -C main x", "stash drop", "stash clear", "stash pop",
    "stash pop && git checkout .", "stash branch y && git reset --hard",
    "reset --soft x && git reset --hard", "update-ref -d refs/heads/x",
    "update-ref refs/heads/x main", "reflog expire --all", "reflog delete HEAD@{1}",
    "gc --prune=now", "filter-branch x", "filter-repo --force", "worktree remove --force x",
    "remote set-url origin x:y", "remote update", "remote -v", "submodule foreach", "status",
    "log --oneline")
# `{dirty}` and `{clean}` are the paths of two repositories. The one of `{spaced}` has a space,
# and something to lose.
OPTIONS = ("-C . ", "-C {dirty} ", "-C {clean} ", "-C $t ", '-C "$t" ', "-C 'my repo' ", "-C '/srv/my repo' ",
           "-C '{spaced}' ", '-C "{spaced}" ', "-C '../my three' ", "-C '' ",
           "-c a.b=c ", '-c "a.b=c d" ', "--git-dir . ", "--git-dir={dirty}/.git ",
           "--work-tree {clean} ", "--namespace n ", "--bare ")
MENTIONS = ('git commit -m "docs: x; git remote set-url y $name"',
            'git commit -m "a\ngit reset --hard" -- *.md',
            'git log --grep "(git remote set-url)" -- *.md',
            'git --git-dir="{dirty}/.git" remote set-url origin "$url"')
RUN_BY_GIT = ("git submodule foreach '%s'", "git -C . submodule foreach '%s'",
              "git rebase --exec '%s' main", "git -c alias.z='!%s' z",
              "git -c core.sshCommand='%s' remote update",
              "git -c alias.z=\"!cd '{spaced}' && %s\" z", "git rebase --exec=\"%s\" main")
OTHERS = ("cd {dirty}", "cd {clean}", "cd '{spaced}'", "echo a", "make a", "rm -rf build", "rm -f x",
          "mv -f a b", "# the git url")
JOINTS = ("\n", " && ", " || ", "; ", " | ", " \\\n  && ", " \\\n  || ", " \\\n ; ", " \\\n",
          "\\\\\n")
WRAPPERS = ("%s", "%s", "bash -c '%s'", 'bash -c "%s"', "bash <<EOF\n%s\nEOF",
            "python3 -c '%s'", "sudo %s", "xargs %s", "echo $(%s)",
            "(%s)", "{ %s; }", "%s &", "%s > f", "for one in 1; do %s; done", "! %s",
            # In these, another program is the one that expands `$(...)`.
            "bash -c '$(%s)'", 'bash -c "\\$(%s)"', "X='$(%s)' make", 'echo "$(%s)" | tee log',
            "bash -c $'cd {clean}\\nmake'; %s", 'bash -c $"echo a; %s"',
            "find . -exec %s \\;", 'X="cd .; %s"; eval "$X"', 'export X="true; %s"; make',
            # For shell_vars.py and heredoc_data.py.
            "t={dirty}\n%s", "t={clean}; %s", "bash <<'EOF'\n%s\nEOF",
            "git commit -F - <<'EOF'\n%s\nEOF", "just agent commit -- f <<'EOF'\n%s\nEOF",
            # A heredoc that is written to a file, with and without a command that can run it.
            "cat > f <<'EOF'\n%s\nEOF\ncd . || exit 1", "cat > f <<'EOF'\n%s\nEOF\nbash f || exit 1",
            "cat > f <<'EOF'\n%s\nEOF\ngit rebase --exec 'sh f' main || exit 1",
            "cat > f <<'EOF'\n%s\nEOF\ngit commit -m x || exit 1",
            "cat > f <<'EOF'\n%s\nEOF\ngit rebase -x ./f main", "cat > f <<'EOF'\n%s\nEOF\ngit bisect run ./f",
            "cat > .git/hooks/pre-commit <<'EOF'\n%s\nEOF\ngit commit -m x",
            "cat > f <<'EOF'\n%s\nEOF\ngit fetch --upload-pack=./f origin",
            "cat > f <<'EOF'\n%s\nEOF\ngit ls-remote --upload-pack=./f .",
            "cat > f <<'EOF'\n%s\nEOF\ngit add f && git commit -m x",
            "cat > f <<'EOF'\n%s\nEOF\necho \"$(bash f)\"", "cat > f <<'EOF'\n%s\nEOF\necho `./f`",
            "cat > f <<'EOF'\n%s\nEOF\necho \"$(git rebase -x ./f main)\"",
            "cat > f <<'EOF'\n%s\nEOF\necho \"$(date)\"",
            # Lines that run nothing of the heredoc, each beside one that can.
            "cat > f <<'EOF'\n%s\nEOF\ngit remote -v", "cat > f <<'EOF'\n%s\nEOF\ngit remote update",
            "cat > f <<'EOF'\n%s\nEOF\ngit worktree list",
            "cat > f <<'EOF'\n%s\nEOF\necho \"$(< f)\"", "cat > f <<'EOF'\n%s\nEOF\necho \"$(< f; bash f)\"",
            "cat > f <<'EOF'\n%s\nEOF\nls .git/hooks 2>/dev/null; git status",
            "cat <<'EOF' >> .git/hooks/pre-commit\n%s\nEOF\ngit commit -m x",
            "tee .git/hooks/pre-commit <<'EOF'\n%s\nEOF\ngit commit -m x",
            "cd .git/hooks && cat > pre-commit <<'EOF'\n%s\nEOF\ngit commit -m x",
            "cat > f <<'EOF'\n%s\nEOF\ncd . || :",
            "cat > f <<'EOF'\n%s\nEOF\necho \"$(git status; < f)\"",
            "cat > f <<'EOF'\n%s\nEOF\necho \"$(cat f > .git/hooks/pre-commit)\" > log; git commit -m x",
            "tee >(bash) <<'EOF'\n%s\nEOF", "cat <<'EOF' > >(sh)\n%s\nEOF",
            # A heredoc that a shell gets through a pipe or a substitution.
            "{ cat <<'EOF'; exit; } | sh\n%s\nEOF", "tee >(bash) <<'EOF' || exit 1\n%s\nEOF",
            "cat <<'EOF' > >(sh) || exit 1\n%s\nEOF")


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


def simple_commands():
    """Each subcommand by itself and in each wrapper. Chance alone would leave some of them
    out, and some rules apply only to a plain command."""
    return [(wrapper.replace("%s", f"git {subcommand}"), state, waits)
            for wrapper in dict.fromkeys(WRAPPERS) for subcommand in SUBCOMMANDS
            for state in ("dirty", "clean")
            for waits in ((True, False) if wrapper == "%s" else (True,))] + [
        (wrapper.replace("%s", f"git -C '{{spaced}}' {subcommand}"), "clean", True)
        for wrapper in dict.fromkeys(WRAPPERS) for subcommand in SUBCOMMANDS]


def commands(seed):
    """[(a command, "dirty" or "clean", whether the program that runs the hook waits for a
    person when it asks)] of one batch."""
    if seed.startswith(SIMPLE):
        start = int(seed.removeprefix(SIMPLE)) * BATCH
        return simple_commands()[start:start + BATCH]
    choose = random.Random(seed)
    return [(write_command(choose), choose.choice(["dirty", "clean"]), choose.random() < 0.85)
            for _ in range(BATCH)]


# ---- the answers ---------------------------------------------------------

def answers(job):
    """[(decision or "", reason)] of one version of the guard to a batch. Each version has
    processes of its own, because its helpers have the same names as those of the other."""
    hooks, seed, places = job
    # The input says which program runs the hook, and not the program that runs this script.
    os.environ.pop("GUARD_ASK_ENFORCED", None)
    if sys.path[0] != hooks:
        sys.path.insert(0, hooks)
    guard = sys.modules.get("guard_that_answers")
    if guard is None:
        guard = sys.modules["guard_that_answers"] = load(
            Path(hooks) / "git_guard.py", "guard_that_answers")
    found = []
    for command, state, waits in commands(seed):
        for name, place in places.items():
            command = command.replace("{%s}" % name, place)
        try:
            # ZCode has this field, and does not wait (`asks_hold` in the guard).
            answer = guard.decide({"tool_name": "Bash", "tool_input": {"command": command},
                                   "cwd": places[state],
                                   **({} if waits else {"hookEventName": "x"})}) or {}
        except Exception as error:  # The hook's `main` asks after an error too.
            answer = guard.answer("ask", "", "git-guard stopped with an error "
                                  f"({type(error).__name__}: {error})")
        given = answer.get("hookSpecificOutput", {})
        found.append((given.get("permissionDecision", ""),
                      given.get("permissionDecisionReason", "")))
    return found


def is_weaker(old, new):
    if RANK[new[0]] != RANK[old[0]]:
        return RANK[new[0]] < RANK[old[0]]
    return old[0] == "ask" and any(part[:REASON_START] not in new[1]
                                   for part in old[1].split("\n\nAlso: "))


def without_git_variables(environment):
    """A git hook sets variables such as GIT_DIR, and git would act on the repository of the
    hook, both here and in the guard."""
    return {name: value for name, value in environment.items() if not name.startswith("GIT_")}


def make_repository(folder, changed):
    """Two branches, `main` and `x`, each with a commit that no other one has, and a stash. With
    `changed`, the tree has a change, a file that git does not know and that `x` has too, and
    one that git ignores."""
    folder.mkdir()
    for name, text in (("f", "a\n"), ("g", "a\n"), ("my file", "a\n"), (".gitignore", "ignored\n")):
        (folder / name).write_text(text)
    environment = {**without_git_variables(os.environ), "GIT_CONFIG_GLOBAL": os.devnull,
                   "GIT_CONFIG_NOSYSTEM": "1"}

    def run(*words):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        *words], cwd=folder, env=environment, check=True, capture_output=True)
    run("init", "-q", "-b", "main")
    # Maintenance that git starts by itself can still be at work when the folder is removed.
    run("config", "maintenance.auto", "false")
    run("config", "gc.auto", "0")
    run("add", ".")
    run("commit", "-qm", "first")
    run("checkout", "-q", "-b", "x")
    (folder / "new").write_text("a\n")
    run("add", ".")
    run("commit", "-qm", "of x")
    run("checkout", "-q", "main")
    run("commit", "-q", "--allow-empty", "-m", "of main")
    (folder / "g").write_text("b\n")
    run("stash", "push", "-q")
    if changed:
        for name in ("f", "my file", "new", "ignored"):
            (folder / name).write_text("b\n")


def batches(count, seed=0):
    """The seeds of all commands: the simple ones, and `count` that chance puts together."""
    return [*(f"{SIMPLE}{number}" for number in range(-(-len(simple_commands()) // BATCH))),
            *(f"{seed}-{number}" for number in range(-(-count // BATCH)))]


def all_answers(hooks, seeds):
    """The answers of the filled-in hooks in a folder to each batch."""
    with tempfile.TemporaryDirectory(prefix="compare-guards-") as scratch:
        places = {state: f"{scratch}/{folder}" for state, folder in FOLDERS.items()}
        for name, place in places.items():
            make_repository(Path(place), name != "clean")
        with ProcessPoolExecutor() as pool:
            # The path of the scratch folder is in some reasons, and differs each time.
            return [[(decision, reason.replace(scratch, "")) for decision, reason in batch]
                    for batch in pool.map(answers, [(str(hooks), seed, places)
                                                    for seed in seeds])]


def differences(seeds, old, new):
    """{"weaker" or "stricter": [(command, where, old answer, new answer)]} for the answers of
    two versions."""
    found = {"weaker": [], "stricter": []}
    for seed, old_batch, new_batch in zip(seeds, old, new, strict=True):
        for (command, state, waits), before, after in zip(commands(seed), old_batch, new_batch,
                                                          strict=True):
            where = f"a {state} repository" + (
                "" if waits else ", where nobody waits for an ask")
            if is_weaker(before, after):
                found["weaker"].append((command, where, before, after))
            elif RANK[after[0]] > RANK[before[0]]:
                found["stricter"].append((command, where, before, after))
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
    hook = HOOK if git(repo, "ls-tree", commit, HOOK) else HOOK_BEFORE
    names = git(repo, "ls-tree", "--name-only", f"{commit}:{hook}").split()
    return {name: git(repo, "show", f"{commit}:{hook}/{name}")
            for name in names if name.endswith(".py")}


def scripts_here(repo):
    return {path.name: path.read_text() for path in sorted((repo / HOOK).glob("*.py"))}


def key_of(rows):
    """Names these weaker answers, without the parts of a reason that can differ."""
    def starts(reason):
        return [part[:REASON_START] for part in reason.split("\n\nAlso: ")]
    parts = sorted([command, where, before[0], after[0], starts(before[1]), starts(after[1])]
                   for command, where, before, after in rows)
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:10]


def deliberate(repo, base):
    """[(key, reason)] of what the commits of the branch say about weaker answers."""
    return DELIBERATE.findall(git(repo, "log", "--no-show-signature", "--format=%B",
                                  f"{base}..HEAD"))


def show(title, rows, most):
    print(f"{title}: {len(rows)}")
    # The shortest ones are the easiest to understand.
    for command, where, before, after in sorted(rows, key=lambda row: len(row[0]))[:most]:
        print(f"  {json.dumps(command)}\n    in {where}")
        for name, (decision, reason) in (("before", before), ("now", after)):
            print(f"    {name + ':':8}{decision or 'no answer':10}{reason[:90]!r}")


def main():
    parser = argparse.ArgumentParser(prog="compare_guards.py",
                                     description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", metavar="REF", default="origin/experimental",
                        help="the branch to compare with (default: origin/experimental)")
    parser.add_argument("--count", type=int, default=20000, help="how many commands to put together by chance")
    parser.add_argument("--seed", type=int, default=0, help="for other commands")
    parser.add_argument("--show", type=int, default=5, help="how many examples to print")
    args = parser.parse_args()
    for name in set(os.environ) - set(without_git_variables(os.environ)):
        del os.environ[name]
    base = load(ROOT / "managed-files/checks/skill-stamps.py").find_base(ROOT, args.base)
    old, new = scripts_at(ROOT, base), scripts_here(ROOT)
    if git(ROOT, "diff", "--name-only", base, "--", f"{HOOK}/*.sh"):
        print("The shell script that starts git-guard changed. It is not compared here: "
              "tests/test_git_guard.py runs it")
    if old == new:
        print("The Python files of git-guard, which decide, are the same as in the base")
        return 0
    with tempfile.TemporaryDirectory(prefix="guards-") as scratch:
        seeds = batches(args.count, args.seed)
        found = differences(seeds, *(
            all_answers(fill_in(scripts, Path(scratch) / name), seeds)
            for name, scripts in (("old", old), ("new", new))))
    show("stricter", found["stricter"], args.show)
    show("weaker", found["weaker"], args.show)
    if not found["weaker"]:
        return 0
    key = key_of(found["weaker"])
    reason = dict(deliberate(ROOT, base)).get(key)
    if reason:
        print(f"on purpose: {reason}")
        return 0
    print("Correct the guard. If each weaker answer is right (--show prints more of them), "
          f"write this line\nin a commit message:\n  Guard-weaker: {key} <why it is right>")
    return 1


if __name__ == "__main__":
    sys.exit(main())
