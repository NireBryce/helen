# Commands

`helen.py` is the only program. A repository that has synced once has a copy, and runs it as
`python3 .helen/helen.py`. In a helen checkout it is `python3 scripts/helen.py`.

## For the skills

| Command | Does | Writes |
| --- | --- | --- |
| `list` | prints each skill of a helen checkout: its name, the path of its `SKILL.md`, and its description. It does not work from the copy in a repository | nothing |
| `sync` | copies the listed skills, links them into `.agents/skills/`, and makes the link `.claude/skills` when that path is free | `skills/remote/`, `helen.py`, `lock.json` and the links |
| `add <skill>` | puts one more skill on the list, removes the repository's own skill of that name, and syncs | `config.toml`, and what `sync` writes |
| `check` | compares the copies with the lock, and looks at the links, the extensions, and each table for workflows, templates, hooks and rules | nothing |

`add` changes only the list in `config.toml` and keeps every other character. It removes
only what the last commit holds, and when it refuses, it has changed nothing.

## For workflows, templates, hooks and rules

`actions`, `templates`, `hooks` and `rules` each have the same four commands:

| Command | Does | Writes |
| --- | --- | --- |
| `actions list` | prints what a helen checkout has, with the settings and their defaults. It does not work from the copy in a repository | nothing |
| `actions compare` | says what `sync` would change in files that it did not write, and prints a key when there is something | nothing |
| `actions sync` | writes the listed files, and removes the ones that are not listed any more | the files, and the lock file of the kind |
| `actions check` | does the part of `helen.py check` that is about this kind | nothing |

`compare` says different things about each kind:

- **Workflows**: what only the old one does and what only the new one does, such as when it
  starts, its permissions, secrets and commands. It names the lines in the repository that
  mention the old one, and each action whose version would change.
- **Templates**: the sections, notes and fields that differ, and the whole change.
- **Hooks**: the whole change of a script, and each entry that the settings would get.
- **Rules**: the whole change, and each rule of the repository that has the name of a shared
  one.

It reads the text of a workflow and does not run it, so read the old one too.

## Options

| Option | For | Meaning |
| --- | --- | --- |
| `--repo DIR` | everything but `list` | a directory in the repository to work on; the current one without it. `compare` and `check` of a kind take it more than once, for several repositories |
| `--update` | `sync`, `add`, `compare` | take the newest commit of the source, and not the one in the lock file |
| `--from DIR` | `sync`, `add`, `compare` | take the files from a local checkout of the source, uncommitted edits included. `check` fails on a copy of uncommitted edits, so that one cannot land unnoticed |
| `--force` | `sync` | write over files that `sync` wrote and somebody edited |
| `--seen KEY` | `sync` of a kind | go on with the change that `compare` printed this key for. Pass the same `--update` and `--from` as to `compare` |

## Network

`check` and `list` use none. `sync`, `add` and `compare` clone the source each time, also
when they stay on the commit in the lock, unless you pass `--from` or the source is a file in
the repository.

## Exit status

| Status | Meaning |
| --- | --- |
| 0 | it did what was asked, or `check` found nothing |
| 1 | it refused, or `check` found a problem |
| 2 | the command line is wrong |

[When helen refuses](troubleshooting.md) explains the messages.
