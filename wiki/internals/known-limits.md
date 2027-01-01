# Known limits

_Last modified: 2026-12-29_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page lists known problems in helen, and a workaround for each. When you fix one,
delete its section in the same pull request.

## Contents

- [The lock file can name a commit that was never pushed](#the-lock-file-can-name-a-commit-that-was-never-pushed)
- [helen does not report a misspelled table](#helen-does-not-report-a-misspelled-table)
- [`compare` does not understand all YAML](#compare-does-not-understand-all-yaml)
- [A rewrapped passage counts as new](#a-rewrapped-passage-counts-as-new)
- [Only some skills can be compiled](#only-some-skills-can-be-compiled)
- [Some steps and rules cannot be followed](#some-steps-and-rules-cannot-be-followed)
- [`check` does not report old copies](#check-does-not-report-old-copies)
- [The `list` commands need a helen checkout](#the-list-commands-need-a-helen-checkout)
- [The tests do not run the workflows](#the-tests-do-not-run-the-workflows)
- [A new version of an action does not reach helen's own workflows](#a-new-version-of-an-action-does-not-reach-helens-own-workflows)

## The lock file can name a commit that was never pushed

`sync --from <checkout>` records the commit of the checkout if it has no uncommitted
changes. If that commit was never pushed to helen, `check` still passes, but the next
`sync` without `--update` fails with `reference is not a tree`. `sync` prints a note when
the checkout knows no remote branch that has the commit. `check` cannot find it, because it
uses no network.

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

## A rewrapped passage counts as new

`portals` takes two texts that differ only in their wrapping for the same text. When two texts
differ in their words, it finds the day of each with `git blame`, which reports the commit that
wrapped the lines differently as their last change. If that happened in helen, helen's text can look
newer than it is, and the first `portals sync` in a repository takes it.

**Workaround:** read the lines `helen's text is from … and would replace the one here` that
`portals compare` prints. To keep your text, write it to `portals/local/<portal>.<rule>.md`.

## Only some skills can be compiled

`portals` puts an extension into a skill only when the skill marks the step that reads the
extension. As of 2026-12-31, `boyscouting` and `ship` do. A change to a numbered step needs no
mark.

**Workaround:** leave the skill out of `skills` in `[portals]`. The agent then reads the
extension from its own file.

## Some steps and rules cannot be followed

As of 2026-12-31, `portals` has these limits:

- **A number that two lists of a skill have cannot be changed.** Several shared skills have
  such numbers. **Workaround:** replace the step that has a number of its own, or add the text
  in an extension.
- **A rule that helen moved and rewrote much in one update is not followed**, because helen
  finds it by how close its text is to the old one. `sync` refuses when the old name is gone,
  and gives a finding when the name has another text. With `source = "here"`, only a rule
  whose text is the same is followed, because there is no copy of the last portals.
- **A block of code that is not indented is not part of the step before it**, so the block
  stays when you drop or replace the step. helen's skills have to indent it
  (`tests/test_skills.py`). A skill from elsewhere is not checked.

## `check` does not report old copies

`check` uses no network, so it cannot find out whether helen has a newer version.

**Workaround:** use the skill `repo-status`. Its script asks helen for its newest commit, and
says when the files are out of date.

## The `list` commands need a helen checkout

A repository has only a copy of `helen.py`. The commands `list`, `actions list`,
`templates list`, `hooks list`, `rules list`, `checks list` and `portals list` read helen's other files, so
they refuse in another repository.

**Workaround:** use a helen checkout, or look in the
[book](../../book/src/introduction.md).

## The tests do not run the workflows

The tests check the text of the workflows that `sync` writes. They cannot show whether
GitHub accepts a workflow.

**Workaround:** run `actionlint` on the workflow, and start it once on GitHub.

## A new version of an action does not reach helen's own workflows

The workflow `update-pins` changes `managed-files/actions/pins.toml`, and not the workflows in
`.github/workflows/`, because its token has no permission for them. When the versions differ,
the job of `update-pins` for the lane `own` fails, and the workflow opens an issue.

**Workaround:** run `python3 scripts/update_pins.py own --write`, and open a pull request.

See also: [design-notes.md](design-notes.md) · [changing helen](00-INDEX.md)
