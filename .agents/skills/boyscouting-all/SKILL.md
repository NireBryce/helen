---
name: boyscouting-all
description: Sweeps a whole repository for small, local cleanups and lands them as one scoped change.
when_to_use: Asked to boyscout the repo or to clean up the small stuff everywhere, as a task of its own and not as a fix noticed during other work.
---

# Boyscouting a whole repository

**Form:** procedure

## Applies to

Use this skill when the user asks to "boyscout the repo" or to "clean up the small
stuff everywhere". The sweep is the task, so you open files that no other task
needed.

Do not use it for:

- a small fix that you notice during other work; use skill `boyscouting`, in that
  task's commit;
- the review of a diff;
- making docs shorter; use skill `trim-docs`;
- a bug, which is a problem where you can say how it fails; use skill `propose-issue`.

## Why this exists

A sweep without a scope and without criteria gives a diff that nobody can review. So
the scope comes first, each candidate has to meet the criteria of skill `boyscouting`,
and the commits are split so that a reviewer can revert one kind of fix and keep the
rest.

## Before you start

- `<repo>` is the checkout to sweep. Read whichever of these exists, and follow it
  where it differs from this file. `<top>` is what `git -C <repo> rev-parse
  --show-toplevel` prints:

  - `<top>/.helen/skills/extensions/boyscouting-all.md`
  - `<top>/.agents/.helen/skills/extensions/boyscouting-all.md`

  If neither exists, look in `AGENTS.md` or `CLAUDE.md` for the linters that the
  repository has, and for the command that runs what CI runs.
- Read "What qualifies" and "What does not qualify" in skill `boyscouting`, and that
  skill's extension. The criteria here are the same, except that the file does not have
  to be one that you were editing already.
- Do all the work in a worktree (skill `use-a-worktree`).

## Steps

1. **Settle the scope.** Unless the user has said it, ask whether it is the whole
   repository, one area, or one kind of fix, such as dead imports or stale comments.
   One question costs less than a diff of the wrong size.

2. **Search.** Run the repository's own linters first, because they find many cases.
   Then search for what they miss: unused names, comments about code that has moved,
   a TODO that is older than the code around it, and short blocks that are
   duplicated.

3. **Check each candidate against the criteria.** It is small and clearly correct. It
   changes no behavior, no interface and no output, and it is not a rename that is
   only a matter of taste. Before you delete something as unused, search for its name
   in every file, in strings and settings too. Send a real bug to skill
   `propose-issue`, and go on with the next candidate.

4. **Make one commit for each kind of cleanup.** Put identical mechanical fixes, such
   as every unused import, in one commit.

5. **Run the repository's checks on each commit**, so that each one can be reverted or
   bisected by itself.

6. **Land it** with skill `ship`: one branch and one pull request. In the description,
   name the scope and each kind of fix. "Cleanup" alone does not tell a reviewer what
   to look for.

## When the sweep grows

If the sweep needs more than about five commits, it has found real work. Stop, and
propose it: one issue for each finding, or one that lists them. A full audit is another
task.

_Version: 1_
_Last modified: 2026-12-27_
