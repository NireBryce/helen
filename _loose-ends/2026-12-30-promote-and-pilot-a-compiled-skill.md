# Handoff: correct 0.2.16, promote it, and try a compiled skill

_Last modified: 2026-12-30_

An LLM agent wrote this note for the session that continues its work. It says what is on
`experimental` and not yet on `main`, what comes next, what the user decided, and what went
wrong on the way.

Delete this file in the pull request that brings a compiled skill to `nixos-configs`, or when all
steps under "What comes next" are done. Where it disagrees with the code or an issue, follow
those.

## Where things are

As of 2026-12-30:

- `experimental` has helen 0.2.16. `main` has 0.2.11, and so does `nixos-configs`. No pull request
  waits in either repository, apart from the one that adds this file.
- The branches and worktrees of the merged pull requests are deleted.

These pull requests are on `experimental`, and not on `main`:

| Pull request | What it brings |
| --- | --- |
| [#105](https://github.com/NireBryce/helen/pull/105) | The hook `remote-path` takes a path in a variable for no path, apart from `$HOME`, `~`, and `${repo:?}` when the URL is a variable too. |
| [#106](https://github.com/NireBryce/helen/pull/106) | `git-guard` reads a folder with a space in the text of another program, and gives every reason when it asks. |
| [#107](https://github.com/NireBryce/helen/pull/107) | helen compiles its own `AGENTS.md`, with `source = "here"` in `[portals]`. |
| [#108](https://github.com/NireBryce/helen/pull/108) | `[portals] skills = [...]` compiles a skill together with the repository's extension. |
| [#109](https://github.com/NireBryce/helen/pull/109) | `git-guard` reads more forms of such a text, asks about a part that it cannot read, and answers before the hook is stopped. `compare_guards.py` generates more commands. |

## Two corrections before a promotion

`experimental` at 0.2.16 fails `just preflight` in `nixos-configs`. A trial in a throwaway clone found
this on 2026-12-30. helen's own CI passes, because it runs neither of these checks:

1. **An unused variable in `scripts/helen.py`.** The first lines of `write_links` set
   `real_directory`, and nothing reads it since #108. The check `py_style.py` of `nixos-configs`
   refuses it. Delete the line.
2. **A name in `hooks/git-guard/git_guard.py` that `nixos-configs` uses too.** #109 gave the class
   `Reader` the attribute `opened`, which is a list. In `nixos-configs`, `CallReader` in
   `.agents/hooks/shell_calls.py` inherits from `Reader` and has a number with that name. The
   reader stops with an error, and two tests of `WorkflowGuard` in `just guards-test` fail. Rename
   `opened` to `open_groups`, and `closed` to `last_group`.

With both corrections made by hand in the clone, `just preflight` passed all 63 steps.

A repository can inherit from `Reader`, so a new attribute of it can break its guards. Say so in a
comment at the class, and add a test with a subclass that has attributes of its own, such as
`opened` and `groups`.

## What comes next

Do these steps in this order. The user confirms each merge.

1. **Make the two corrections** in one pull request to `experimental`, with
   `python3 scripts/stamp.py update`.

2. **Repeat the trial in a new clone of `nixos-configs`.** In `.helen/config.toml`, add the line
   `ref = "experimental"` above `skills = [...]`. The file has no such line, and without it the sync
   takes `main` and reports no problem. Then run:

   ```sh
   python3 .helen/helen.py sync --all --update
   python3 .helen/helen.py check
   just preflight
   ```

   The sync has to print the new version, as in `helen: version 0.2.11 -> <new version>`. `just
   preflight` includes `just wiki-lint`, and took about 90 seconds.

3. **Ask the user whether to promote.** They were asked at the end of the last session and did not
   answer that question. `AGENTS.md` allows a promotion only when they ask for it. Then open the pull
   request with `ship.py open --promote`, review it, and ask before the merge. "Promoting one branch
   to another" in the skill `ship` has the details.

4. **Sync `nixos-configs` to the new version**, in a worktree and a pull request there. Follow that
   repository's `AGENTS.md`: it has its own commands for worktrees, commits and pull requests. Read
   the diff of `git_guard.py` and `remote-path-stop.py`, because they run on the user's computer.

5. **Use the first compiled skill there.** This is the last part of
   [#84](https://github.com/NireBryce/helen/issues/84). Add `skills = ["boyscouting"]` to
   `[portals]` in its `config.toml`, and run `portals sync`. In the clone, 0.2.16 compiled the skill
   with the real extension, `check` and `just wiki-lint` passed, and the text read well from start to
   end. The whole `just preflight` has not run with a compiled skill.

6. **Mark the step in the other skills**, if the user likes the result. A skill can be compiled only
   when its step that reads the extension is between `<!-- block:<skill>.extension -->` markers.
   Only `boyscouting` has them. As of 2026-12-30, `nixos-configs` has 25 extensions.

## What the user decided

- **Markers keep the keyword `block`**, and everything else says "portal".
- **The last pull request was good enough** after its long review. The user agreed to stop there
  (2026-12-30). `git-guard` still does not follow each way to run a text. Do not start another
  round of corrections unless the user asks, or a real command shows a problem.
- **"Review and merge" is an approval for the pull requests of that task.** It is not one for a
  promotion to `main`.

## What went wrong, and what to do instead

The work on `git-guard` took hours, and the user asked whether the agent was looping. #109 had nine
rounds of review. Three things caused this:

- **Each round corrected only the cases that the review named.** Some corrections caused the
  findings of the next round.
- **`compare_guards.py` got the new forms of commands too late.** It takes about 30 seconds, and
  finds an answer that got weaker. Extend it before you change the guard (§33 in [lessons
  learned](../wiki/internals/lessons-learned.md)).
- **Nobody set an end.** A review of a program that reads shell always finds one more spelling. After
  two rounds, show the user what is left, and ask whether to go on.

A finding is a reason to hold a merge when the pull request causes it. When `experimental` has the
same problem, put it on a list for the user.

**The trial came too late.** Five pull requests were merged before anybody synced `experimental`
into `nixos-configs`. When a change touches `scripts/helen.py` or a hook, run the trial before the
merge.

## Small things that are open

- **Some tests make commits with the git config of the person who runs them.** When that config
  signs commits, each one asks for an approval, and the test fails after about a minute with
  `returned non-zero exit status 128`. This happened on 2026-12-29 in `tests/test_find_records.py`
  and `tests/test_check_handoff.py`. `GIT_CONFIG_GLOBAL=/dev/null` in front of the test command does
  not help, because `tests/__init__.py` deletes each variable that starts with `GIT_`. The likely
  correction is to set `GIT_CONFIG_GLOBAL` and `GIT_CONFIG_NOSYSTEM` there, after the loop. A
  suggested session in the user's editor has this task. Its text says that the variable in front of
  the command helps, which is wrong.
- **The last commits of #107, #108 and #109 had tests and CI, and no review of their own.** They are
  small. The promotion pull request shows them again.
- **A relative link in an extension** is corrected in the usual forms only. [The chapter about
  portals](../book/src/portals.md) lists them.
- **The older note** [2026-12-28-block-compiler.md](2026-12-28-block-compiler.md) has the reasons
  behind #84 and the ideas that were dropped. Read it before you change how portals work.

## Useful commands

Run all tests, some at the same time:

```sh
printf '%s\n' tests/test_*.py | xargs -n 1 -P 6 python3 -m unittest
```

One test of `git-guard` has a time limit of 10 seconds. It takes about 4 seconds alone, and failed
several times when two sets of tests ran at once. Run it alone before you believe such a failure.

Compare the guard with the one on `experimental`, also with other generated commands:

```sh
python3 scripts/compare_guards.py
python3 scripts/compare_guards.py --seed 7
```

After you change a file in `.helen/portals/local/` or `portals/`, compile `AGENTS.md` again. Do not
edit `AGENTS.md` itself:

```sh
python3 scripts/helen.py portals sync
```

When a commit fails because signing was refused, tell the user and wait. Do not turn signing off,
and do not try again in a loop: each try opens a prompt on their screen.
