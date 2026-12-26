# Design notes

_Last modified: 2026-12-26_

This page gives the reasons for decisions in helen's design. Read the section about a
mechanism before you change it. The commit in parentheses introduced the decision.

## Contents

- [Skills are copied into each repository](#skills-are-copied-into-each-repository)
- [Extensions are read from the repository that is being changed](#extensions-are-read-from-the-repository-that-is-being-changed)
- [The commit is in a separate lock file](#the-commit-is-in-a-separate-lock-file)
- [`helen.py` is copied with the skills](#helenpy-is-copied-with-the-skills)
- [`sync` requires a key from `compare`](#sync-requires-a-key-from-compare)
- [Each table has its own lock file](#each-table-has-its-own-lock-file)
- [Rules go into a separate folder](#rules-go-into-a-separate-folder)
- [Functions are copied between scripts](#functions-are-copied-between-scripts)
- [`ship` asks one question](#ship-asks-one-question)
- [Extensions are read from the repository that is being
  changed](#extensions-are-read-from-the-repository-that-is-being-changed)
- [The commit is in a separate lock file](#the-commit-is-in-a-separate-lock-file)
- [`helen.py` is copied with the skills](#helenpy-is-copied-with-the-skills)
- [`sync` requires a key from `compare`](#sync-requires-a-key-from-compare)
- [Each table has its own lock file](#each-table-has-its-own-lock-file)
- [Rules go into a separate folder](#rules-go-into-a-separate-folder)
- [Functions are copied between scripts](#functions-are-copied-between-scripts)
- [`ship` asks one question](#ship-asks-one-question)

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

## `helen.py` is copied with the skills

`check` can then run in CI without a helen checkout (cd32be8).

## `sync` requires a key from `compare`

In the first version, `actions sync --replace` replaced a workflow without showing the
differences. A user could lose a schedule, a permission or a message without noticing.
`sync` therefore requires the key that `compare` prints together with the differences
(0f9feb5).

## Each table has its own lock file

Workflows, templates, hooks and rules each have a lock file, so a repository can update
one of them and leave the others at their commit (c2746bc, e6bc9e3).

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

See also: [lessons-learned.md](lessons-learned.md) · [known-limits.md](known-limits.md)
· [changing helen](00-INDEX.md)
