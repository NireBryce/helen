# When helen refuses

helen stops before it changes anything when it could lose something of yours. This page has
its messages, with `…` for the part that differs. `check` prints one line for each problem.

## About the skills

| Message | What it means | What to do |
| --- | --- | --- |
| `needs exactly one of` | there is no `config.toml`, or there is one in `.helen/` and one in `.agents/.helen/` | write one, or delete the one that you do not use |
| `no lock.json; run sync` | nothing was synced yet | run `sync` from a helen checkout |
| `refusing to overwrite:` | somebody edited a file that `sync` wrote | read the edit with `git diff`. Move it to an extension or a setting, or [to helen](../../wiki/guides/changing-a-shared-file.md). Then run `sync --force` |
| `edited: …` | the same, from `check` | the same |
| `already there and not made by sync:` | the repository has a skill of its own with that name | run `add <skill>`, which replaces it, or move it to `skills/local/` under another name |
| `both shared and local: …` | a skill is on the list and in `skills/local/` | keep one of them |
| `helen has no skill named …` | the name is wrong, or the skill is newer than the commit in the lock | compare the name with [the list](skills.md), or run `sync --update` |
| `extension of no listed skill: …` | an extension has the name of a skill that is not on the list | list the skill, or rename or delete the extension |
| `Claude Code does not see …` | `.claude/skills` is a real folder, so the links in `.agents/skills/` are not found | move its skills to `skills/local/`, delete it, and run `sync` |
| `synced from uncommitted edits; …` | `sync --from` copied a checkout with edits | land them in helen, and run `sync --update` |
| `refusing to remove …` | `add` would delete a file that the last commit does not hold | commit it, or ask whose it is |
| `cannot edit \`skills\` in …` | the list in `config.toml` has a form that `add` cannot change safely | add the name by hand, and run `sync` |

## About workflows, templates, hooks and rules

| Message | What it means | What to do |
| --- | --- | --- |
| `this changes what this repository has: …` | `sync` would change a file that it did not write | run `compare`, read it, and pass its key with `--seen` |
| `refusing to replace …` | the last commit does not hold the file as it is, so git could not give it back | commit it |
| `… changed since the last sync; …` | the table in `config.toml` is not the one that the files were written with | run the `sync` that it names |
| `takes only` | a setting has a name that does not exist | compare it with the ones that the message lists |
| `has to set` | a setting has no default | set it |
| `cannot be used here` | a value has a sign that means something in YAML or a shell | use another value. A setting for free text takes nearly everything |
| `belongs to another owner, who could change what runs here` | the source is a repository of another owner | read what you would take from it, and add it to `trusted` |
| `is not pinned to a commit` | an action in a workflow has a tag or a branch as its version | write the commit, or have helen set it: [Versions of actions](workflows.md#versions-of-actions) |
| `Dependabot changes the versions of actions too` | both would update the same lines | see [Versions of actions](workflows.md#versions-of-actions) |
| `… does not run on …, by …` | the script of a hook is there and no entry runs it | run `hooks sync` |
| `is gone from config.toml, and what it wrote is still here` | a table was deleted before its files were | put it back with an empty list, and run its `sync` |

## Others

- **`git … failed:` with `reference is not a tree`.** The lock names a commit that the source
  does not have. That happens after `sync --from` a checkout with a commit that was never
  pushed. Push it, or run `sync --update`.
- **`invalid choice`.** The copy of `helen.py` in the repository is older than the command.
  Run `sync --update`.
- **`this helen has no …/`.** From `list` in a repository, it means that only a helen checkout
  can do this. From another command, the commit in the lock is older than this kind of file:
  use `--update`.
- **`no skills here`.** `list` works only in a helen checkout.
