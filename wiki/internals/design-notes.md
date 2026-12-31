# Design notes

_Last modified: 2026-12-29_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page gives the reasons for decisions in helen's design. Read the section about a
mechanism before you change it. The commit in parentheses introduced the decision.

## Contents

- [Skills are copied into each repository](#skills-are-copied-into-each-repository)
- [Extensions are read from the repository that is being changed](#extensions-are-read-from-the-repository-that-is-being-changed)
- [The commit is in a separate lock file](#the-commit-is-in-a-separate-lock-file)
- [Versions are numbers in the files](#versions-are-numbers-in-the-files)
- [`helen.py` is copied with the skills](#helenpy-is-copied-with-the-skills)
- [`sync` requires a key from `compare`](#sync-requires-a-key-from-compare)
- [Each table has its own lock file](#each-table-has-its-own-lock-file)
- [Rules go into a separate folder](#rules-go-into-a-separate-folder)
- [Functions are copied between scripts](#functions-are-copied-between-scripts)
- [`ship` asks one question](#ship-asks-one-question)
- [`git-guard` has its own reader of shell commands](#git-guard-has-its-own-reader-of-shell-commands)
- [`portals` compares paragraphs](#portals-compares-paragraphs)
- [A base for each replaced rule](#a-base-for-each-replaced-rule)

## Skills are copied into each repository

A cloud session has only the files that are committed in the repository, so the skills
have to be committed there. People can edit a committed copy by mistake. The hashes in
the lock file let `check` find such an edit (cd32be8).

## Extensions are read from the repository that is being changed

A skill can run from a copy, from a helen checkout or from a plugin. In the last two
cases, the extension is not near the skill's own file. Every skill therefore looks for
the extension in the repository that the agent is changing (cd32be8).

## The commit is in a separate lock file

`sync` writes the commit and the hashes to `lock.json`, so that only people edit
`config.toml` (cd32be8). The command `add` is an exception: it adds a name to the list
`skills`. It refuses if it cannot do so without changing the rest of the file (834d0bb).

The lock file also has the day on which the files were last compared with helen's newest
commit. The commit alone does not show this, because it stays the same when helen has
nothing newer. The skill `repo-status` reads the day, so that it asks helen only once a week.

## Versions are numbers in the files

The commit in a lock file says which files a repository has, but not whether another commit
is older, unless you have helen's history. A number in each file can be compared without it,
also between copies in two repositories. `sync` uses it to refuse an older file.

`scripts/stamp.py` writes the numbers, and CI compares them with the branch that the pull
request goes to, because people forget to change a number by hand. The date line has the
form that `nixos-configs` used at the end of its skills since 2026-12-15.

`add` compares days and not versions, because the versions of two skills with separate
histories say nothing about each other.

## `helen.py` is copied with the skills

`sync` copies `helen.py` together with the skills, so that `check` can run in CI without a
helen checkout (cd32be8).

## `sync` requires a key from `compare`

In the first version, `actions sync --replace` replaced a workflow without showing the
differences. A user could lose a schedule, a permission or a message without noticing.
`sync` therefore requires the key that `compare` prints together with the differences
(0f9feb5).

## Each table has its own lock file

Workflows, templates, hooks, rules, checks and portals each have a lock file, so a repository can
update one of them and leave the others at their commit (c2746bc, e6bc9e3).

## Rules go into a separate folder

helen writes rules into `.claude/rules/helen/`, so that it never overwrites a rule of
the repository that has the same name. `compare` names such rules, so that a person can
remove the repeated text (6ca0a2e).

## Functions are copied between scripts

A repository can have one skill without another, so the script of a skill cannot import
code from another skill. Scripts that need the same function each have a copy.
`tests/test_copies.py` fails if the copies differ (f6602e1).

## `ship` asks one question

`ship.py ready` prints what would be merged and a `land` command for that commit.
`ship.py land` refuses if the pull request has a different commit or new comments. The
user can therefore approve the merge and the deletion of the branch with one answer, and
nothing is merged that they did not see (97a5de3).

## `git-guard` has its own reader of shell commands

`git-guard` was a bash script that searched the text of a command with patterns. Each way to
write a word, such as quotes or an escape, needed a pattern of its own, and a search for
`git reset --hard` looked like the command. `git_guard.py` splits a command into words as the
shell does, so the rules compare words.

Python's `shlex` splits words too. It does not say which words the shell would change, such as
`$name` or `*`, and it does not recognize heredocs or `$(...)`. The guard has to recognize all
of these, because it must not treat a word as final when the shell would still change it.

`git-guard-pretooluse.sh` stays as the file that Claude Code starts. Settings and tests of
other repositories name it, and it can say that nothing was checked when Python is missing.
`shell_vars.py` and `heredoc_data.py` stay separate files, because other repositories test
them.

## `portals` compares paragraphs

Two texts of a rule are compared paragraph by paragraph, so that a new wrapping does not open a
decision again. The hashes of the files stay hashes of the lines, because a new wrapping changes
what `sync` writes, and `check` has to report that (2026-12-31).

## A base for each replaced rule

Days tell which of two texts is newer, and not which one somebody changed. `sync` therefore
keeps helen's text of each replaced rule. `git blame` stays for the first adoption, where there is
no base (2026-12-31).

See also: [lessons-learned.md](lessons-learned.md) · [known-limits.md](known-limits.md)
· [changing helen](00-INDEX.md)
