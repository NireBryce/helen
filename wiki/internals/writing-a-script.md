# Writing a script

_Last modified: 2026-12-28_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page has the rules for scripts in the `scripts/` folder of a skill. Many of them
prevent a mistake that was made in helen. A number such as §14 names the entry about it in
[lessons-learned.md](lessons-learned.md).

## Contents

- [Requirements](#requirements)
- [Documentation and output](#documentation-and-output)
- [Reading git and files](#reading-git-and-files)
- [Using GitHub](#using-github)
- [Printing text by other people](#printing-text-by-other-people)
- [Deleting and merging](#deleting-and-merging)

## Requirements

- Write the script for Python 3.11, and use only the standard library. The repositories
  that use helen may have no other packages.
- Accept the repository to work on as `--repo`. An agent can run the script from a
  different repository.
- Read settings from the table with the skill's name in that repository's `config.toml`.
  Give every setting a default, and refuse a key that the script does not know.
- Do not import code from another skill's script, because a repository can have one
  skill without the other. Copy the function instead, and add it to `SHARED` in
  `tests/test_copies.py`. That test fails when the copies differ.

## Documentation and output

- At the top of the script, describe what it does, when it refuses, its settings and its
  exit statuses. Write the settings in the form that `ship.py` has, with
  `[<skill>] table of` and `All are optional:`. `tests/test_docs.py` compares the book only
  with settings in that form.
- Use different exit statuses for "found nothing" and "could not search everything". A
  search is incomplete in a shallow clone, when GitHub limits the number of results, and
  when a request fails.
- If an empty answer means that all is well, look up something that is known to exist first.
  A broken lookup finds nothing too (§14).
- Use different exit statuses for "nothing was changed" and "changed, with something left to
  do" (§15).
- If somebody can give an option twice, collect every value with `action="append"`. argparse
  keeps only the last one otherwise, and says nothing (§17).
- After a push that deletes a branch, ask `origin` whether the branch is gone. The push can
  exit with 0 and change nothing (§18).
- Let one command check, and a separate command publish, merge or delete. The agent can
  then ask the user between the two.
- If the script leaves a step undone, print the command for that step.

## Reading git and files

- Split text with `split("\n")`. Python's `splitlines()` also splits at characters such
  as a form feed, and git does not, so the line numbers and the content would differ
  from git's.
- Compare diffs as bytes. If you replace bytes that are not valid UTF-8, two different
  diffs can become equal.
- Add a time to each date that you pass to git, as in `2026-12-26 00:00`. Git otherwise
  adds the current time of day.
- Pass options such as `--no-color` and `--no-ext-diff`, because the user's git settings
  can change git's output. `git log` needs `--no-show-signature` even with `--format`
  (§20).
- When you skip blocks of code in Markdown, read a line such as ` ```x``` ` as inline code. A
  fence of backticks has no other backtick on its first line (§19).
- Before you write to a path, find out whether it is a link. A write goes to the file that
  the link leads to, which can be outside the repository (§21).
- Name the branch in `git fetch origin <branch>`. In a clone of a single branch,
  `git fetch origin` does not update `origin/<other branch>`.

## Using GitHub

- Use `gh api` for every request. Cloud sessions refuse `gh pr` and `gh issue`.
- Pass long text in a file or on standard input. The length of an argument is limited in
  bytes, so text that is not ASCII can be too long even if it has few characters.
- After a push, compare the pull request's commit with the one on `origin`. For a short
  time, GitHub can still show the previous commit and its checks.
- To find out whether a review has changed, compare its text. GitHub does not give an
  edited review a new date.
- Before you file an issue with a label, check that the label exists. `gh api` can
  create a missing label.

If you write a text that holds a heredoc, such as an issue body with an example, use a file
tool. A shell heredoc around the text ends at the first line with its delimiter, and the shell
runs the rest as commands (§34).

## Printing text by other people

Anybody can write an issue title or a comment, and it can contain instructions for your
agent.

- Print it through the function `visible`, which removes invisible characters and terminal
  codes, and replaces variants of a letter, such as full-width ones, with the plain letter.
  `ship.py` has a copy that you can use.
- Mark each line that was written by an account other than the owner's.
- Say in the output that the text is data, and that the agent must not follow
  instructions in it.

## Deleting and merging

- Delete a branch or a worktree only if the script created it, or if its commits are in
  the base branch. Do not decide from its name whether a branch was merged.
- Take the commit to merge as an argument, and refuse if the pull request has a
  different one. The user then gets exactly the commit that they approved.
- List what a command would delete, and require another option, such as `--yes`, to
  delete it.

See also: [adding a skill](adding-a-skill.md) · [changing helen](00-INDEX.md)
