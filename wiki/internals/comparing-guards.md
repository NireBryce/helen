# Comparing two versions of `git-guard`

_Last modified: 2026-12-30_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page explains how to find out whether a change to `git-guard` lets commands pass that it
stopped before. The tests of the guard have only the commands that somebody thought of.

## Contents

- [Run the script](#run-the-script)
- [When an answer is weaker on purpose](#when-an-answer-is-weaker-on-purpose)
- [Extend it](#extend-it)

## Run the script

When you change `managed-files/hooks/git-guard/`, run this script before you open the pull request:

```sh
python3 scripts/compare_guards.py
```

It writes about 20,000 commands, asks the guard of your checkout and the one of `experimental`
about each, and runs none of them. The first ones are each git subcommand in each wrapper, such
as `bash -c`. Chance puts the others together. It fails when an answer allows more than before, or when the guard
asks and leaves out a reason that it gave before. CI runs it for each pull request to
`experimental`.

Read the stricter answers too. The script does not fail for them, and a question that nobody
needs costs attention.

## When an answer is weaker on purpose

Some corrections make the guard ask less, for example when it asked about a command without git.
Read the commands that the script prints. If each weaker answer is right, say why in a commit
message, with the key that the script prints:

```text
Guard-weaker: 3f0c9a41be a plain rm after a continued line is no git command
```

The script then succeeds. The key stands for exactly the weaker answers that you read. When a
later commit makes other answers weaker, the script fails again and prints another key.

## Extend it

The script finds only mistakes in commands that it can write. Before you teach the guard a new
form of a command, add that form here, so that the script checks the first version of your change
(§33 in [lessons learned](lessons-learned.md)). When a review finds a mistake that
it missed, add the part that was missing, such as an option, to the lists at the top of
`scripts/compare_guards.py`. A new rule of the guard needs a command in `SUBCOMMANDS`. `tests/test_compare_guards.py` plants mistakes in the guard, and
checks that the script finds them.

See also: [how `git-guard` works](git-guard.md) · [developing helen](developing.md) · [lessons learned](lessons-learned.md) ·
[changing helen](00-INDEX.md)
