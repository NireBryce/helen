# Known limits

_Last modified: 2026-12-27_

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

## `compare` does not show changes to files that helen wrote

`compare --update` prints `nothing that this repository has changes` even if
`sync --update` would write a newer version of a workflow, a template, a hook, a rule or a
check. `compare` shows only changes to files that helen did not write.

**Workaround:** run `sync --update` for that table, such as `hooks sync --update`, then read
`git diff`.

## The lock file can name a commit that was never pushed

`sync --from <checkout>` records the commit of the checkout if it has no uncommitted
changes. If that commit was never pushed to helen, `check` still passes, but the next
`sync` without `--update` fails with `reference is not a tree`.

**Workaround:** commit the copies only after the commit is on helen's `main`. To repair
a lock file, run `sync --update`. For the lock file of a table, such as `hooks-lock.json`,
run `sync --update` for that table.

## helen does not report a misspelled table

If you write `[hoks]` instead of `[hooks]` in `config.toml`, helen ignores the table and
`check` passes. helen cannot tell that the name is wrong, because the script of any
skill can have its own table. For the same reason, it ignores a misspelled `source` or
`ref` at the top of the file. helen does report a misspelled key inside the tables of
workflows, templates, hooks, rules and checks.

**Workaround:** if a setting has no effect, check the name of its table first.

## `compare` does not understand all YAML

If the old workflow uses braces, as in `on: {push: {branches: [main]}}`, `compare`
prints the words between them as separate events.

**Workaround:** read the old workflow yourself.

## `check` does not report old copies

`check` uses no network, so it cannot find out whether helen has a newer version.

**Workaround:** run `sync --all --update` when you update your other dependencies.

## The `list` commands need a helen checkout

A repository has only a copy of `helen.py`. The commands `list`, `actions list`,
`templates list`, `hooks list`, `rules list` and `checks list` read helen's other files,
which they expect in the folder above the one that has `helen.py`. In another repository,
the last five fail with a message that suggests `--update`, which does not help. If that
folder has files of its own with the same name, such as `.agents/hooks/` beside
`.agents/.helen/`, the command lists those files instead.

**Workaround:** use a helen checkout, or look in the
[book](../../book/src/introduction.md).

## The tests do not run the workflows

The tests check the text of the workflows that `sync` writes. They cannot show whether
GitHub accepts a workflow.

**Workaround:** run `actionlint` on the workflow, and start it once on GitHub.

See also: [design-notes.md](design-notes.md) · [changing helen](00-INDEX.md)
