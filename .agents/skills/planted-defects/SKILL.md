---
name: planted-defects
description: Tests a checker by planting one known defect for each of its checks in a throwaway copy of the repository.
when_to_use: Changing, refactoring or updating a linter or checker whose run on the real tree reports nothing, comparing the output of two versions of a checker, or asked whether a check still catches anything.
---

# Testing a checker with planted defects

**Form:** procedure

## Applies to

Use this skill when a checker reports nothing on the real tree, and you have to know
that it would report something:

- the repository's own checker or linter changed, or the version of one that it uses;
- two versions of a checker have to be compared.

Do not use it in place of a new checker's own tests. Those go in the same commit as
the checker. This skill is for a checker that passes its tests and the real tree.

## Why this exists

"No findings" can mean that the tree is clean, or that the checker no longer reads the
files. The output is the same in both cases. A checker's own tests use its own
examples, so they miss a change in how it reads this repository's settings, paths and
files.

## Before you start

- `<repo>` is the checkout whose checker you are testing. Read whichever of these
  exists, and follow it where it differs from this file. `<top>` is what `git -C
  <repo> rev-parse --show-toplevel` prints:

  - `<top>/.helen/skills/extensions/planted-defects.md`
  - `<top>/.agents/.helen/skills/extensions/planted-defects.md`

- Work in a throwaway copy, because nobody may ship these edits. Skill
  `use-a-worktree` makes one with `worktree.py scratch <ref>`. Never plant a defect in
  a shared checkout, or on a branch that you will push.
- Have each version of the checker ready to run on that copy.
- **Run each version on the unmodified copy first**, and keep the output. If one
  reports something, find out why before you plant anything.

## Steps

1. **List the checks to cover**, from the checker itself, such as its help or its
   registry, and not from memory. Take at least those that CI relies on, and one from
   each way that checks are loaded, such as a plugin.

2. **Choose one defect for each check, each in a file of its own.** Make it the
   smallest edit that the check exists to catch, such as a link to a missing file.
   Write down the check, the file and the finding that you expect, before you run
   anything.

3. **Plant all of them** in the copy, and run `git add -A` there. A checker that lists
   files with `git ls-files` does not see a new file that is not staged. Do not
   commit: a hook can change or repair what you planted.

4. **Run each version**, keep each output in a file, and read the exit status of the
   checker itself. `checker | tail` gives the status of `tail`. Each version has to
   fail.

5. **Compare the output with the list from step 2.** Each defect has to appear, named
   by its check and its file. If a defect is missing, its check no longer works. If
   there is a finding that you did not plant, it is a side effect of an edit, or the
   checker reads the tree in another way than before.

6. **Compare the versions with each other**, with `diff`. Explain each difference that
   the checker's own change does not announce.

7. **Remove the copy**, with `worktree.py drop <path>`. To plant a second set, run
   `worktree.py reset <path>` first.

8. **Report the list and the result**, and claim no more than it shows. It shows that
   the checker still catches each kind of defect that you planted, with this
   repository's settings. It says nothing about a kind that you did not plant.

## If something fails

- **A defect is not reported.** Check the defect first. Read in the check's source
  what it matches: a link in a code block, for example, is not a link. If the defect is
  right, the checker is wrong. Report that, and do not keep changing the defect until
  the checker reports something.
- **Every version misses the same defect.** The check never caught it here. Report it
  as a gap, and not as something that the change broke.
- **The unmodified copy has findings.** It may differ from what CI checks, in its base
  commit or in an untracked file. Make it again from the branch that work lands on.
- **The run takes much longer than on the real tree.** The checker may be walking
  `.git` or a linked directory.

_Version: 1_
_Last modified: 2026-12-27_
