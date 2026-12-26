# Known limits

_Last modified: 2026-12-26_

This page lists what helen does not do as of the date above, and what to do instead. Each entry
was seen by running the command, or is stated in the script itself. Take an entry out in the
change that removes the limit.

## Contents

- [`compare` is silent about helen's own files](#compare-is-silent-about-helens-own-files)
- [The lock can name a commit that nobody else has](#the-lock-can-name-a-commit-that-nobody-else-has)
- [A misspelled table is not reported](#a-misspelled-table-is-not-reported)
- [`compare` knows a part of YAML](#compare-knows-a-part-of-yaml)
- [`check` cannot say that something is out of date](#check-cannot-say-that-something-is-out-of-date)
- [A copied repository cannot run `list`](#a-copied-repository-cannot-run-list)
- [No test runs a workflow](#no-test-runs-a-workflow)

## `compare` is silent about helen's own files

After the first `sync`, `compare --update` prints `nothing that this repository has changes`, also
when a newer version of the same file would be written. It speaks only about files that `sync` did
not write.

**Instead:** run `sync --update`, and read `git diff`.

## The lock can name a commit that nobody else has

`sync --from <checkout>` records the commit of a checkout that has no edits, also when that commit
was never pushed. `check` passes. The next `sync` without `--update` then fails with `reference is
not a tree`.

**Instead:** commit the result only after the commit is on helen's `main`, or run `sync --update`.

## A misspelled table is not reported

`[hoks]` in `config.toml` does nothing, and `check` passes. Any other table can belong to the
script of a skill, so `helen.py` does not know which names are wrong. A misspelled key inside a
table is an error.

**Instead:** when a setting has no effect, compare the name of its table first.

## `compare` knows a part of YAML

`leaves` in `scripts/helen.py` reads the YAML that workflows usually have. It does not read a map
inside braces, such as `on: {push: {branches: [main]}}`, and then prints its words one by one.

**Instead:** read the old workflow too, as `compare` says.

## `check` cannot say that something is out of date

It uses no network. A repository stays on its commit for as long as nobody runs `sync --update`,
and nothing says so.

**Instead:** run it now and then, for example when you update other dependencies.

## A copied repository cannot run `list`

The copy of `helen.py` in a repository has no skills or templates beside it. So `list`, and `actions
list` and the like, need a helen checkout.

**Instead:** the book has the [skills](../../book/src/skills.md) and the settings of each kind.

## No test runs a workflow

The tests check the text that `sync` writes. Whether GitHub accepts a workflow, and what it does,
shows only a run there.

**Instead:** run `actionlint`, start the workflow by hand once, and say which of the two you did.

See also: [design-notes.md](design-notes.md) · [inside helen](00-INDEX.md)
