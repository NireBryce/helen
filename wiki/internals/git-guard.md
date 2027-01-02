# How `git-guard` works

_Last modified: 2027-01-02_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page is for somebody who changes `git-guard`, the hook that denies or asks before a git
command that can lose work. The book's chapter on
[hooks and rules](../../book/src/hooks-and-rules.md#git-guard) describes what a user sees.

## Contents

- [The files](#the-files)
- [How it decides](#how-it-decides)
- [Text that a heredoc writes](#text-that-a-heredoc-writes)
- [Change it](#change-it)

## The files

The guard is in `managed-files/hooks/git-guard/`:

| File | What it does |
| --- | --- |
| `git-guard-pretooluse.sh` | the command that Claude Code runs. Its header lists what the guard stops. When the Python script cannot run, it says that nothing was checked |
| `git_guard.py` | decides about one command. Its docstring describes the steps |
| `shell_vars.py` | resolves the variables that a command assigns at its start |
| `heredoc_data.py` | takes the text of a commit message out of a command |

helen installs a copy in `.agents/hooks/`, which `python3 scripts/helen.py hooks sync` writes.
Do not edit the copy.

## How it decides

`decide` in `git_guard.py` gets the command and answers with a deny, an ask or nothing:

1. `read_commands` reads the command as the shell does, and runs none of it.
2. `Line` sorts each command: a git command, a `cd`, a command that only prints or searches
   ("data"), or another program, which can do anything.
3. `Walk` follows the git commands with the folder of each. For one that discards something,
   it runs `git status`, and denies the command when work would be lost.
4. `reasons_to_ask` asks about the commands in `ASKS`, which `git status` cannot judge, such as
   a forced push.

When the guard is not sure what a command does, it asks.

## Text that a heredoc writes

The guard reads the text of a heredoc as commands only when something in the line could run
it. Without this, writing a note that names `git push -f` would ask.

`Line` reads the text when one of the commands is another program. `can_run_written_text`
covers the ways to run a text without one:

- a `>(...)`;
- a git command that `is_harmless` does not accept. `HARMLESS` lists the subcommands that run
  no program which the line names, and `HARMLESS_OPTIONS` the options before a subcommand;
- another program inside `$(...)` or backticks, which `line_commands` reads;
- a write into a place in `GIT_RUNS_FROM`, such as a hooks folder, in a line with a git
  command.

`exit`, `return` and `:` run nothing. They count as data only in a line without git and
without a substitution.

The lists name what is harmless, so that a command or an option which nobody listed gets the
text read. Keep it that way: to quiet an ask, add to a list of harmless things, after you have
checked that the command runs no program which the line or a file can name.

## Change it

Make a change to the guard in this order, so that the tests and the comparison can fail
before the change passes them.

1. Add the case to `tests/test_git_guard.py` first, and see it fail. Add a case that has to
   stay silent, or one that still has to ask, for the other direction.
2. Add the new form of a command to `scripts/compare_guards.py`, and see it find the mistake
   that you expect (§33 in [lessons learned](lessons-learned.md)).
3. Change the guard, and run `python3 scripts/helen.py hooks sync`.
4. [Compare the guard](comparing-guards.md) with the one of `experimental`. Read each weaker
   answer.
5. Run `python3 scripts/stamp.py update` and `python3 scripts/tests.py`.

A review of the guard tends to find one more way of writing the same command. After two rounds,
ask the person who directs you whether to go on.

In a commit message, a pull request or an issue, say what the guard enforces and how you
tested it. Do not say what got past it, because this repository is public.

See also: [comparing guards](comparing-guards.md) · [known limits](known-limits.md) ·
[changing helen](00-INDEX.md)
