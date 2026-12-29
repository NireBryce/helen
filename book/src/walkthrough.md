# A walk-through

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This chapter copies two of helen's skills into a small repository. After you copy the first
skill, you write your repository's own rules for it, and see how helen reports an edit to
the copy. The second skill replaces one that the repository already has.

You need git and Python 3.11 or newer. Run the commands in an empty directory. In a
block, each line that starts with `$` is a command, and the lines under it are its
output. A block without `$` lines is the content of a file; the sentence above the block
names the file.

helen prints the commit that it copies from, such as `28fad7beba54`. You will see a
different commit. The rest of the output should be the same, because a test runs this
chapter ([`tests/test_book.py`](../../tests/test_book.py)).

## Create the example repository

Clone helen, and create a repository next to it:

<!-- walkthrough: run -->
```console
$ git clone -q https://github.com/NireBryce/helen
$ git init -q demo
$ cd demo
```

Give the repository a skill for searching its history. Save this as
`.agents/skills/git-archaeology/SKILL.md`:

<!-- walkthrough: file .agents/skills/git-archaeology/SKILL.md -->
```md
---
name: git-archaeology
description: Finds the commit that changed something.
---

# Finding a commit

Run `git log -S'<text>'`. Releases are cut on the branch `stable`, so search it too.
```

## Choose a skill

List the shared skills that you want in `.helen/config.toml`:

<!-- walkthrough: file .helen/config.toml -->
```toml
skills = ["use-a-worktree"]
```

Commit both files, then run the `sync` command of helen's script:

<!-- walkthrough: run -->
```console
$ git add -A
$ git commit -qm "docs: a skill, and the config of helen"
$ python3 ../helen/scripts/helen.py sync
linked .agents/skills/use-a-worktree
linked .claude/skills
synced 1 skill(s) from helen 28fad7beba54
```

`sync` created these files:

<!-- walkthrough: run -->
```console
$ git status --short --untracked-files=all
?? .agents/skills/use-a-worktree
?? .claude/skills
?? .helen/helen.py
?? .helen/lock.json
?? .helen/skills/remote/use-a-worktree/SKILL.md
?? .helen/skills/remote/use-a-worktree/scripts/worktree.py
```

- `.helen/skills/remote/` contains an exact copy of each skill that you listed.
- `.agents/skills/use-a-worktree` and `.claude/skills` are links, because agents look
  for skills in those two places.
- `.helen/lock.json` records the commit of helen that the copy came from, and a hash of
  each file.
- `.helen/helen.py` is a copy of the script. The remaining commands use this copy, and
  no longer need the helen checkout.

Commit all of them, so that agents in other checkouts and in cloud sessions have the
skill too. Then run `check`, which compares the files with the lock file:

<!-- walkthrough: run -->
```console
$ git add -A
$ git commit -qm "feat: use helen's skill for worktrees"
$ python3 .helen/helen.py check
ok: 1 shared, 0 local
```

## Add your repository's own rules

A shared skill contains nothing about your repository. Write what your repository adds
to it in a separate file, the **extension**. The first step of the skill tells the agent
to read that file, and to follow it where it differs from the skill. Save this as
`.helen/skills/extensions/use-a-worktree.md`:

<!-- walkthrough: file .helen/skills/extensions/use-a-worktree.md -->
```md
# use-a-worktree in demo

- Name a branch after its ticket: `feat/123-short-name`.
- Run `make setup` in a new worktree before the tests, because they need the test data.
```

The skill also has a script, which creates the worktree. The script does not read the
extension. It reads its settings from a table in `config.toml` that has the name of the
skill. Add the setting `base`, the branch that new branches start from:

<!-- walkthrough: file .helen/config.toml -->
```toml
skills = ["use-a-worktree"]

[use-a-worktree]
base = "origin/main"
```

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py check
ok: 1 shared, 0 local
$ git add -A
$ git commit -qm "docs: how demo uses worktrees"
```

[The skills](skills.md) lists the settings of each skill.

## Edit a copy, and see `check` fail

Add a line to the copy of the skill, and run `check` again:

<!-- walkthrough: run -->
```console
$ echo "Always ask first." >> .helen/skills/remote/use-a-worktree/SKILL.md
$ python3 .helen/helen.py check
edited: skills/remote/use-a-worktree/SKILL.md
$ echo $?
1
```

`check` uses no network, so you can run it in CI and in a git hook.

`sync` refuses to overwrite the edit:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py sync
refusing to overwrite:
  edited: skills/remote/use-a-worktree/SKILL.md
Make the change in helen or in an extension, then run sync with --force
```

To keep an edit like this one, move it. Put it in the extension if it is true only for
your repository, or in helen if it is true for every repository. This example does not
need the edit, so overwrite it:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py sync --force
synced 1 skill(s) from helen 28fad7beba54
$ git status --short
```

## Replace a skill that you already have

helen also has a skill named `git-archaeology`. `add` lists it in `config.toml`, removes
the repository's skill of that name, and runs `sync`. It refuses to replace a skill that can
be [newer](how-it-works.md#versions) than helen's. You committed the old skill today, so
`add` would refuse here. You know what the old skill says, so use `--force`:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py add git-archaeology --force
added git-archaeology to .helen/config.toml
removed .agents/skills/git-archaeology; to read it, run git show HEAD:.agents/skills/git-archaeology/SKILL.md
linked .agents/skills/git-archaeology
synced 2 skill(s) from helen 28fad7beba54
left to do: compare the old skill with the shared one, and put what is
true only in this repository in .helen/skills/extensions/git-archaeology.md
left to do: find what names the old files: git grep -n -e git-archaeology
```

`add` refuses to remove a file with changes that are not committed, so you can restore
the old skill from git. The old skill said that releases are cut on the branch `stable`,
which is true only for this repository. Move that line to the extension,
`.helen/skills/extensions/git-archaeology.md`:

<!-- walkthrough: file .helen/skills/extensions/git-archaeology.md -->
```md
# git-archaeology in demo

- Releases are cut on the branch `stable`, so search it too.
```

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py check
ok: 2 shared, 0 local
$ git add -A
$ git commit -qm "feat: use helen's skill for searching the history"
```

## Take a newer version

`sync` takes the skills from the commit in `lock.json`. `sync --update` takes them from
helen's newest commit instead:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py sync --update
synced 2 skill(s) from helen 28fad7beba54
```

The commit is the same here, because helen has nothing newer than the clone from the
start of this chapter. After a real update, read `git diff` before you commit, because
your agents will follow the new text.

## Next

- [Sharing hooks, rules and templates](shared-files.md) shows how to add helen's other
  files.
- [Setting up helen](setting-up.md) shows how to run `check` in CI, and two ways to use
  the skills without copying them.
- [Adopting helen](../../wiki/guides/adopting-helen.md) gives an order of steps for a
  repository that already has many skills.
