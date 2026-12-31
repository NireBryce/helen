# Developing helen

_Last modified: 2026-12-31_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page explains how to run helen's tests, what CI runs, and how to get a change
merged. A number such as §10 names an entry in [lessons-learned.md](lessons-learned.md).

## Contents

- [What you need](#what-you-need)
- [Run the tests](#run-the-tests)
- [What the tests cover](#what-the-tests-cover)
- [What CI runs](#what-ci-runs)
- [Get a change merged](#get-a-change-merged)
- [Bring `experimental` to `main`](#bring-experimental-to-main)
- [Release a security fix](#release-a-security-fix)
- [Test a change in another repository](#test-a-change-in-another-repository)

## What you need

Install Python 3.11 or newer, git, bash and `jq`. helen has no other dependencies and no
build step. Without `jq`, the tests of the hooks that need it are skipped, and the result
still says `OK`.

## Run the tests

CI runs the test files in parallel, with this command:

```sh
printf '%s\n' tests/test_*.py | xargs -n 1 -P "$(nproc)" python3 -m unittest
```

Its exit status is not 0 if a test in any file failed. This command runs the same tests one
after the other, which takes several minutes:

```sh
python3 -m unittest discover -t . -s tests
```

To run a single file, name it:
`python3 -m unittest tests.test_helen`.

If you change a script that reads a language, such as the hooks for shell or `check_draft.py`
for Markdown, also compare it with a program that knows the language, such as bash or a
CommonMark parser, on generated input (§24). Add each difference that matters as a test.

## What the tests cover

The text at the top of each test file says what the file covers. There are four groups:

- **Tests of a skill's script**, such as `tests/test_ship.py`. They create a temporary
  repository and replace `gh` and `claude` with fake programs, so they never contact
  GitHub or run a model.
- **Tests of `helen.py`**, in `tests/test_helen.py`, `tests/test_actions.py`,
  `tests/test_templates.py`, `tests/test_hooks.py` and `tests/test_sync_all.py`. They
  create a small copy of helen and a repository that uses it.
- **Tests of the hooks and checks**, in `tests/test_git_guard.py`,
  `tests/test_reminders.py`, `tests/test_session_start.py` and `tests/test_checks.py`.
  They run each script in the form that `helen.py` writes into a repository.
- **Tests of helen's own files.** `tests/test_skills.py` checks the format of each
  skill, `tests/test_copies.py` checks functions that are copied between scripts, and
  `tests/test_docs.py` and `tests/test_book.py` check the [docs](../meta/00-INDEX.md).

`tests/__init__.py` removes the environment variables that git sets when it runs a hook.
If you run the tests from a git hook, these variables would otherwise make the tests
change your real repository.

The same file keeps git from reading your own config, because a config that signs commits would
ask you for an approval at each commit of a test. A test that needs a setting, such as
`user.name`, sets it in the repository that it creates.

## What CI runs

`.github/workflows/check.yml` runs for each pull request and each push to `experimental`
or `main`. It runs the tests with two versions of Python, and factcheck. For a pull request,
it also runs `scripts/stamp.py check`, which fails when a shared file changed and its
version did not. `guard.yml` runs [`scripts/compare_guards.py`](comparing-guards.md).

`.github/workflows/promotion.yml` fails for a pull request to `main` that does not come from
`experimental` and is not a security fix.

`.github/workflows/update-pins.yml` runs each day. It opens pull requests that change
`actions/pins.toml`, using `scripts/update_pins.py`. The comment at the top of the
workflow says which of them need a person's approval. It also fails when helen's own
workflows are not at the versions in `actions/pins.toml`.

CI does not check the workflows that helen writes into other repositories. After you
change one, [check it with `actionlint`](adding-a-shared-file.md#check-it).

## Get a change merged

To get a change into helen:

1. Create a worktree with a new branch. The skill `use-a-worktree` has the steps.
2. Write a test that fails without your change. If the test expects success before a time
   limit, make the limit long, because a CI runner can be slow (§10).
3. Make the change.
4. Correct the docs in the same pull request. The skill `docs-sync` explains how to find
   the pages.
5. If you changed a file that helen shares, run `python3 scripts/stamp.py update`. It sets
   the versions and the dates.
6. Open a pull request to `experimental`. The skill `ship` has the steps, and takes the branch
   from `.helen/config.toml`. A person approves the merge.

helen has no releases. Other repositories copy from whatever commit is the newest on
`main` when they update, so every commit on `main` has to work. If a change requires
other repositories to do something, say so in the commit message.

## Bring `experimental` to `main`

GitHub's default branch stays `main`, because `helen.py`, the plugins of Claude Code and the
links in the docs take what is there. Changes reach it only by a pull request from
`experimental`:

1. Try `experimental` in a clone of a repository that uses helen: set `ref = "experimental"` in
   its `config.toml`, run `helen.py sync --all --update`, and run that repository's checks.
2. Run `python3 plugins/agent-workflow/skills/ship/scripts/ship.py open --promote --title
   "<title>" <body-file>`. "Promoting one branch to another" in the skill `ship` has the rest.
   The merge keeps both branches.

## Release a security fix

When a security advisory affects an action, the workflow `update-pins` opens a pull request to
`main`. It changes only `actions/pins.toml` and the last number of helen's version, so that the
fix does not wait for what is on `experimental`.

1. Read the advisory and the release that fixes it. Then merge the pull request with the skill
   `ship`, and pass `--base main`.
2. Bring `main` to `experimental`: on a new branch from `experimental`, run `git merge
   origin/main`. If VERSION in `scripts/helen.py` conflicts, take a number above both. Open a
   pull request to `experimental`.

Other repositories take the fix from `main` when they sync. Nothing opens a pull request there.

A security fix in helen's own files, such as a hook, lands on `experimental` like any other
change. `scripts/stamp.py update` raises the last number of the version there. Then suggest a
promotion to the user, with what else it would bring (skill `security-release`).

## Test a change in another repository

Run `helen.py sync --from <your helen checkout>` in the other repository. It copies your
uncommitted changes; [Changing a shared
file](../guides/changing-a-shared-file.md#make-the-change-and-test-it) has the steps.
Use a clone that you can delete if the change could damage files.

See also: [`AGENTS.md`](../../AGENTS.md) · [changing helen](00-INDEX.md)
