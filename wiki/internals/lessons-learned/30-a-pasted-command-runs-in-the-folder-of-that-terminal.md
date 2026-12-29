# 30. A pasted command runs in the folder of that terminal

_Last modified: 2026-12-28_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page has the full example for §30 in [the lessons](../lessons-learned.md): a command
that was meant to correct the remote of helen changed the remote of `nixos-configs`.

## Contents

- [What happened](#what-happened)
- [What git shows](#what-git-shows)
- [What to write](#what-to-write)
- [How to check and repair it](#how-to-check-and-repair-it)

## What happened

On 2026-12-28, `origin` in a checkout of helen had a typo: `hellen.git` with two l's. An
agent told the user to correct it with this command:

```sh
git remote set-url origin git@github.com:NireBryce/helen.git
```

The command does not say which checkout it is for. The user pasted it into another terminal,
which was open in a checkout of `nixos-configs`. After that, both checkouts were wrong:

| Checkout | `origin` before | `origin` after | What it should be |
| --- | --- | --- | --- |
| helen | `NireBryce/hellen` | `NireBryce/hellen` | `NireBryce/helen` |
| `nixos-configs` | `NireBryce/nixos-configs` | `NireBryce/helen` | `NireBryce/nixos-configs` |

The user took the typo for corrected. The agent found the mistake when it saw the old name in
helen's checkout again, and then compared the remotes of the other checkouts. Nobody had
pushed in between. A push from `nixos-configs` would have sent its branches to helen, and a
script that reads `origin` could have opened an issue or a pull request in the wrong
repository.

## What git shows

git gives no sign that the command ran in the wrong repository. This is the same mistake in
two new repositories, with git 2.56.0 on 2026-12-28. The first command ran in the folder
`nixos-configs`, and the last two in the folder that contains both repositories:

```text
$ git remote set-url origin git@github.com:NireBryce/helen.git
$ echo $?
0
$ git -C helen remote -v
origin	git@github.com:NireBryce/hellen.git (fetch)
origin	git@github.com:NireBryce/hellen.git (push)
$ git -C nixos-configs remote -v
origin	git@github.com:NireBryce/helen.git (fetch)
origin	git@github.com:NireBryce/helen.git (push)
```

## What to write

Name the checkout in the command, with its full path. The command then changes the same
repository in every terminal:

```sh
git -C /full/path/to/helen remote set-url origin git@github.com:NireBryce/helen.git
```

This holds for every command that you give to the user and that changes a repository, such as
`git config`, `git reset` or `git push`. The hooks `git-guard` and `remote-path` check only
`git remote set-url`.

## How to check and repair it

After a change to a remote, look at the checkout that you wanted to change:

```sh
git -C /full/path/to/helen remote -v
```

If it still shows the old URL, the command ran somewhere else. Look at the remotes of the
other checkouts that were open. Do not push or fetch in one with a wrong `origin` before you
have set the right URL, with its full path.

See also: [lessons learned](../lessons-learned.md) ·
[hooks and rules](../../../book/src/hooks-and-rules.md)
