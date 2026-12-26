# Developing helen

_Last modified: 2026-12-26_

This page says how to run what CI runs, and how a change gets from a branch into other
repositories.

## Contents

- [What you need](#what-you-need)
- [Run the tests](#run-the-tests)
- [What the tests are](#what-the-tests-are)
- [What CI runs](#what-ci-runs)
- [Land a change](#land-a-change)
- [Try it in a repository](#try-it-in-a-repository)

## What you need

Python 3.11 or newer, git, bash and `jq`. There is nothing to install or build. The tests of the
hooks skip themselves without `jq`, so read whether any were skipped.

## Run the tests

```sh
python3 -m unittest discover -t . -s tests
```

That runs one file after the other, and takes minutes. Each file is independent of the others,
so this is faster on a computer with several cores:

```sh
ls tests/test_*.py | xargs -n 1 -P "$(nproc)" python3 -m unittest
```

`xargs` exits with a status other than 0 when any file failed. For one file, run `python3 -m
unittest tests.test_helen`.

## What the tests are

Each file says at its top what it covers. They come in three kinds:

- **Of a script**, such as `tests/test_ship.py`. They run it on a repository that is made for
  the test, with a stand-in for `gh` or `claude` on `PATH`. No test reaches GitHub or a model.
- **Of `helen.py`**: `tests/test_helen.py`, `tests/test_actions.py`, `tests/test_templates.py`
  and `tests/test_hooks.py`. They make a small helen and a repository that uses it.
- **Of this repository**: `tests/test_skills.py` for the form of each skill,
  `tests/test_copies.py` for functions that several scripts have a copy of, and
  `tests/test_docs.py` and `tests/test_book.py` for the [docs](../meta/00-INDEX.md).

`tests/__init__.py` clears the variables that git sets for a hook. Without that, a test that
runs from a git hook would act on the repository of the hook.

## What CI runs

`.github/workflows/check.yml` runs on each pull request, and on each push to `main`. It runs the
tests on the oldest and the newest supported Python, and factcheck on the docs.

`.github/workflows/update-pins.yml` runs each day. It opens the pull requests that change
`actions/pins.toml`, by what `scripts/update_pins.py` finds. The description at the top of each of
the two says what waits for a person.

No test runs `actionlint` on the workflows that helen writes. Run it by hand after a change to
one ([steps](adding-a-shared-file.md#check-it)).

## Land a change

1. Work on a branch in its own worktree, with skill `use-a-worktree`.
2. Write the case that shows the mistake or the new behavior first, and see it fail.
3. Correct the docs in the same change, with skill `docs-sync`.
4. Open a pull request to `main`, with skill `ship`. A person confirms the merge.

helen has no releases and no changelog. A repository takes a commit of `main` when it runs
`sync --update`. So each commit on `main` has to work, and a change that needs something from
those repositories says so in its message.

## Try it in a repository

`sync --from <this checkout>` copies uncommitted edits into a repository:
[Changing a shared file](../guides/changing-a-shared-file.md#change-it-and-try-it). For a new
kind of behavior, do it on a clone that you can throw away.

See also: [`AGENTS.md`](../../AGENTS.md) · [inside helen](00-INDEX.md)
