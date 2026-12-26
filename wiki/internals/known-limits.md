# Known limits

_Last modified: 2026-12-26_

This page lists known problems in helen, and a workaround for each. When you fix one,
delete its section in the same pull request.

## Contents

- [`compare` does not show changes to files that helen wrote](#compare-does-not-show-changes-to-files-that-helen-wrote)
- [The lock file can name a commit that was never pushed](#the-lock-file-can-name-a-commit-that-was-never-pushed)
- [helen does not report a misspelled table](#helen-does-not-report-a-misspelled-table)
- [`compare` does not understand all YAML](#compare-does-not-understand-all-yaml)
- [`check` does not report old copies](#check-does-not-report-old-copies)
- [The `list` commands need a helen checkout](#the-list-commands-need-a-helen-checkout)
- [The tests do not run the workflows](#the-tests-do-not-run-the-workflows)
- [`compare` does not show changes to files that helen
  wrote](#compare-does-not-show-changes-to-files-that-helen-wrote)
- [The lock file can name a commit that was never
  pushed](#the-lock-file-can-name-a-commit-that-was-never-pushed)
- [helen does not report a misspelled table](#helen-does-not-report-a-misspelled-table)
- [`compare` does not understand all YAML](#compare-does-not-understand-all-yaml)
- [`check` does not report old copies](#check-does-not-report-old-copies)
- [The `list` commands need a helen checkout](#the-list-commands-need-a-helen-checkout)
- [The tests do not run the workflows](#the-tests-do-not-run-the-workflows)

## `compare` does not show changes to files that helen wrote

`compare --update` prints `nothing that this repository has changes` even if
`sync --update` would write a newer version of a workflow, a template, a hook or a rule.
`compare` shows only changes to files that helen did not write.

**Workaround:** run `sync --update`, then read `git diff`.

## The lock file can name a commit that was never pushed

`sync --from <checkout>` records the commit of the checkout if it has no uncommitted
changes. If that commit was never pushed to helen, `check` still passes, but the next
`sync` without `--update` fails with `reference is not a tree`.

**Workaround:** commit the copies only after the commit is on helen's `main`. To repair
a lock file, run `sync --update`.

## helen does not report a misspelled table

If you write `[hoks]` instead of `[hooks]` in `config.toml`, helen ignores the table and
`check` passes. helen cannot tell that the name is wrong, because the script of any
skill can have its own table. helen does report a misspelled key inside a table.

**Workaround:** if a setting has no effect, check the name of its table first.

## `compare` does not understand all YAML

If the old workflow uses braces, as in `on: {push: {branches: [main]}}`, `compare`
prints the words between them as separate events.

**Workaround:** read the old workflow yourself.

## `check` does not report old copies

`check` uses no network, so it cannot find out whether helen has a newer version.

**Workaround:** run `sync --update` when you update your other dependencies.

## The `list` commands need a helen checkout

A repository has only a copy of `helen.py`. The commands `list`, `actions list`,
`templates list`, `hooks list` and `rules list` read helen's other files, so they fail
there.

**Workaround:** use a helen checkout, or look in the
[book](../../book/src/introduction.md).

## The tests do not run the workflows

The tests check the text of the workflows that `sync` writes. They cannot show whether
GitHub accepts a workflow.

**Workaround:** run `actionlint` on the workflow, and start it once on GitHub.

See also: [design-notes.md](design-notes.md) · [changing helen](00-INDEX.md)
