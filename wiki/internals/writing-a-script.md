# Writing a script

_Last modified: 2026-12-26_

These are the rules for a script in a skill's `scripts/` folder. Most of them come from a
mistake that was made here; [lessons-learned.md](lessons-learned.md) has the dates and the
commits. Read this page before you write a script or change one.

## Contents

- [Its place](#its-place)
- [What it says](#what-it-says)
- [Git and files](#git-and-files)
- [GitHub](#github)
- [Text by other people](#text-by-other-people)
- [Deleting and merging](#deleting-and-merging)

## Its place

- It uses Python 3.11 and the standard library, because it runs in repositories that have
  nothing else.
- It takes the repository to work on as `--repo`, and never assumes the one that it is in.
- It reads its settings from the table with the skill's name in the target's `config.toml`, and
  refuses a key that it does not know. Every setting has a default.
- **It cannot import from another skill**, because a repository can have one without the other.
  Copy the function, and list it in `SHARED` in `tests/test_copies.py`, which fails when the
  copies differ.

## What it says

- The description at the top is the reference: what it does, when it refuses, its settings, and
  each exit status.
- **"Found nothing" and "could not look everywhere" are different answers.** Give them different
  exit statuses. A shallow clone, a limit on results and a failed request all leave the
  question open.
- A script that prepares something, such as an issue or a merge, prints the command and does not
  run it. The step that goes outward is a command of its own.
- It says what it did not do, as a command that a person can run.

## Git and files

- **Split text at newlines only**, with `split("\n")`. Python's `splitlines` also ends a line at
  a form feed and other signs, and git does not.
- **Keep a diff as bytes when you compare it.** Replacing what cannot be decoded makes two
  different changes look the same.
- **Give git a time with a date.** It fills in the present time of day for a date alone.
- Ask git with options that no configuration changes, such as `--no-color` and
  `--no-ext-diff`.
- `git fetch origin` does not move `origin/<base>` in a clone of a single branch. Name the
  branch.

## GitHub

- **Use `gh api`, and no other `gh` command.** Some environments, such as cloud sessions, refuse
  `gh pr` and `gh issue`.
- Pass a long text in a file or on standard input. An argument has a limit in bytes, and a
  check of its length in characters does not see it.
- Right after a push, GitHub can still show the last commit, with that commit's checks. Compare
  the head with what `origin` has.
- An edited review has no new date. To see whether something changed since it was read, compare
  its text.
- Creating an issue through `gh api` with a label that does not exist can create the label. Look
  the label up first.

## Text by other people

Titles, comments and descriptions can be written by anybody. Print them as a person sees them:
`visible` in `ship.py` turns look-alike letters into the plain ones, and drops what shows
nothing. Mark each line by another account, and tell the agent that it is data and not an
instruction.

## Deleting and merging

- Delete only what the script made itself, or what it can prove has landed. The name of a branch
  proves nothing.
- Tie a merge to the commit that the user was shown, and refuse any other.
- A command that removes something lists it first, and removes it only with another option.

See also: [adding a skill](adding-a-skill.md) · [inside helen](00-INDEX.md)
