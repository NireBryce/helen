# Design notes

_Last modified: 2026-12-26_

This page says why helen works the way it does. Read the note before you change the thing that
it is about. The commit has the full message.

## Contents

- [Copies, and not a link to helen](#copies-and-not-a-link-to-helen)
- [The extension is read from the repository that is changed](#the-extension-is-read-from-the-repository-that-is-changed)
- [The lock is not in `config.toml`](#the-lock-is-not-in-configtoml)
- [`helen.py` is copied too](#helenpy-is-copied-too)
- [`compare` prints a key](#compare-prints-a-key)
- [Each kind has its own lock](#each-kind-has-its-own-lock)
- [Rules have a folder of their own](#rules-have-a-folder-of-their-own)
- [Scripts hold copies of functions](#scripts-hold-copies-of-functions)
- [`ship` asks once](#ship-asks-once)

## Copies, and not a link to helen

A skill is copied into a repository and committed there. A cloud session and an editor see only
what the repository holds, and a copy changes only when somebody syncs. The cost is that a copy
can be edited, which is what the lock and `check` are for (cd32be8).

## The extension is read from the repository that is changed

A skill does not look beside its own file for the extension. It looks in the repository that the
agent changes. So one text works in all three cases: when the skill was copied, when the agent
started in helen, and when it came as a plugin (cd32be8).

## The lock is not in `config.toml`

`config.toml` stays a file that people write by hand, so the commit and the hashes are in one that
only `sync` writes. `add` is the exception. It changes one list, and refuses when it cannot do that
without touching anything else (cd32be8, 834d0bb).

## `helen.py` is copied too

`check` then runs in CI with no checkout of helen and no network (cd32be8). This is also why the
script is a single file and uses only the standard library.

## `compare` prints a key

The first version of `actions sync` had an option `--replace`, which wrote over a workflow and
showed nothing. A workflow that is replaced can lose a permission, a schedule or a message that a
doc describes. Now `sync` needs the key that `compare` prints, so somebody has at least been shown
the difference (0f9feb5).

## Each kind has its own lock

A repository can take the newest hooks without the newest skills. Since the templates came, the
code of `actions` takes a kind of file as its argument, and each kind has its table and its lock
(e6bc9e3).

## Rules have a folder of their own

helen writes rules into `.claude/rules/helen/`, so a shared rule never replaces one of the
repository with the same name. `compare` names such a pair, and a person takes out what both say
(6ca0a2e).

## Scripts hold copies of functions

Two scripts that need the same function each have a copy, because a repository can have one skill
without the other. `tests/test_copies.py` fails when the copies differ, or when a script has one
that is not listed (f6602e1).

## `ship` asks once

`ship.py ready` changes nothing, and prints the `land` command for one commit. `land` refuses
when the commit or the comments are not the ones that the user was shown. So one question can
cover the merge and the deletion of the branch, and nothing lands that nobody saw (97a5de3).

See also: [lessons-learned.md](lessons-learned.md) · [known-limits.md](known-limits.md) ·
[inside helen](00-INDEX.md)
