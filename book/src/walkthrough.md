# A walk-through

This chapter puts two of helen's skills into a small repository. It copies one in, checks
the copy, adds what only this repository needs, and then replaces a skill that the
repository had already with the shared one.

Run the commands in an empty directory. In a block, each line that starts with `$` is a
command, and the lines under it are what it prints. A block without `$` lines is the
content of the file that the sentence above it names. You need git and Python 3.11 or
newer.

The commit that helen prints, such as `28fad7beba54`, will be another one for you.
Everything else should be the same: a test runs this chapter
([`tests/test_book.py`](../../tests/test_book.py)).

## Get helen and a repository

Clone helen, and make a repository beside it:

<!-- walkthrough: run -->
```console
$ git clone -q https://github.com/NireBryce/helen
$ git init -q demo
$ cd demo
```

The repository has a skill of its own, for searching its history. Save this as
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

The folder `.helen/` holds what a repository tells helen. `config.toml` in it lists the
shared skills that you want. Save this as `.helen/config.toml`:

<!-- walkthrough: file .helen/config.toml -->
```toml
skills = ["use-a-worktree"]
```

Commit both files, and run `sync` from the helen checkout:

<!-- walkthrough: run -->
```console
$ git add -A
$ git commit -qm "docs: a skill, and the config of helen"
$ python3 ../helen/scripts/helen.py sync
linked .agents/skills/use-a-worktree
linked .claude/skills
synced 1 skill(s) from helen 28fad7beba54
```

These are the files that it wrote:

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

- `.helen/skills/remote/` holds an exact copy of each skill that you listed.
- `.agents/skills/use-a-worktree` and `.claude/skills` are links. Agents look for skills
  there.
- `.helen/lock.json` records the commit of helen that the copy came from, and a hash of
  each file.
- `.helen/helen.py` is a copy of the tool. From here on the repository does not need the
  helen checkout.

Commit them all. An agent that starts in this repository now finds the skill, and so does
one in a cloud session, which has only what is committed.

<!-- walkthrough: run -->
```console
$ git add -A
$ git commit -qm "feat: use helen's skill for worktrees"
$ python3 .helen/helen.py check
ok: 1 shared, 0 local
```

## Add what is true only here

A shared skill knows nothing about your repository. Its first step tells the agent to read
a file beside it, the **extension**, and to follow that where the two differ. Save this as
`.helen/skills/extensions/use-a-worktree.md`:

<!-- walkthrough: file .helen/skills/extensions/use-a-worktree.md -->
```md
# use-a-worktree in demo

- Name a branch after its ticket: `feat/123-short-name`.
- Run `make setup` in a new worktree before the tests, because they need the test data.
```

The script of a skill reads values from `config.toml` instead, in a table with the name of
the skill. This one says where new branches start:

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

## What happens when somebody edits a copy

Change the copy, as a well-meaning person or agent might, and check again:

<!-- walkthrough: run -->
```console
$ echo "Always ask first." >> .helen/skills/remote/use-a-worktree/SKILL.md
$ python3 .helen/helen.py check
edited: skills/remote/use-a-worktree/SKILL.md
$ echo $?
1
```

`check` uses no network, so it can run in CI and in a git hook. `sync` does not write over
the edit either:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py sync
refusing to overwrite:
  edited: skills/remote/use-a-worktree/SKILL.md
Make the change in helen or in an extension, then run sync with --force
```

A line that is true only here belongs in the extension. One that is true everywhere
belongs in helen, where every repository gets it. Here the edit is not worth keeping, so
write over it:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py sync --force
synced 1 skill(s) from helen 28fad7beba54
$ git status --short
```

## Replace a skill of your own

helen has a skill `git-archaeology` too. `add` puts it on the list, removes the
repository's own, and syncs:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py add git-archaeology
added git-archaeology to .helen/config.toml
removed .agents/skills/git-archaeology; to read it, run git show HEAD:.agents/skills/git-archaeology/SKILL.md
linked .agents/skills/git-archaeology
synced 2 skill(s) from helen 28fad7beba54
left to do: compare the old skill with the shared one, and put what is
true only in this repository in .helen/skills/extensions/git-archaeology.md
left to do: find what names the old files: git grep -n -e git-archaeology
```

It removes only what the last commit holds, so nothing is lost. The old skill said one
thing that the shared one cannot know, which is where releases are cut. Save it as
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

`sync` stays on the commit in `lock.json`, so nothing changes until you ask for it.
`--update` moves to the newest commit of helen:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py sync --update
synced 2 skill(s) from helen 28fad7beba54
```

There was nothing newer here. When there is, read `git diff` before you commit: it is what
your agents will follow from then on.

## Next

- [Sharing hooks, rules and templates](shared-files.md) does the same for other files.
- [Setting up helen](setting-up.md) has the other ways to use the skills, and a check in CI.
- [Adopting helen](../../wiki/guides/adopting-helen.md) is for a repository that has many
  skills already.
