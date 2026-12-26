# How `helen.py` works

_Last modified: 2026-12-26_

`scripts/helen.py` is one file on purpose: `sync` copies it into each repository, so that the
repository can check itself. This page says which part of it does what. The description at the
top of the file has the exact behavior of each command.

## Contents

- [The two halves](#the-two-halves)
- [Reading a repository](#reading-a-repository)
- [The skills](#the-skills)
- [The other kinds](#the-other-kinds)
- [Filling a file in](#filling-a-file-in)
- [Comparing](#comparing)
- [The settings of Claude Code](#the-settings-of-claude-code)
- [Checking](#checking)

## The two halves

`main` in `scripts/helen.py` builds the command line, and drops the variables that a git hook
exports, which would lead every call of git to another repository.

`list`, `add`, `sync` and `check` are for skills. `actions`, `templates`, `hooks` and `rules` are
four entries of the table `KINDS`, and share all their code. A `Kind` has the name of its table,
the key of its list, its folder in helen, the usual place of its files, and a function that finds
such files in another repository. To add a fifth kind, start there.

## Reading a repository

`Target` is the repository to work on. It finds the config folder, reads `config.toml` and
`lock.json`, and knows what `sync` owns: `written_files` lists those files with their hashes, and
`edited` compares them with the lock. `links` says which links there have to be, and `unseen`
which skills Claude Code would not find.

`Managed` is the same for one kind: its table, and its own lock file.

## The skills

`cmd_sync` calls `sync`, in this order:

1. Refuse when a skill is both shared and local, or a copy was edited.
2. Refuse when the path of a link is taken (`check_links_free`).
3. Get helen: `fetch` clones it at the commit of the lock or, with `--update`, at the newest one.
   `local_source` takes a checkout for `--from`, and has no commit for one with edits.
4. Refuse when a skill does not exist there, or holds a link.
5. Delete `skills/remote/` and copy every listed skill anew, with `helen.py`.
6. Write the lock, and the links (`write_links`).

`cmd_add` does the same with one more name. `with_skill` puts it into the text of `config.toml`
and then compares what the old and the new text mean, because it does not know all of TOML.
Nothing is written or removed until `sync` can refuse no more, which is when it calls `prepare`.

## The other kinds

`cmd_compare` and `cmd_write` both start with a `Plan`: what `sync` would write, and what would
change in the repository. So the two cannot come to different answers.

`load_setup` gets the source as a `Setup`, which has the text of each file, its place, and the
versions of actions:

| `source` | Function |
| --- | --- |
| `"helen"` | `helen_setup` |
| `"owner/name"` | `repository_setup`. It checks the owner first |
| a `.toml` file | `written_setup` |

`cmd_write` refuses in this order: an edited file, a change without its key, and a file that git
could not give back. After that it writes, sets the versions of actions in the repository's own
workflows (`pin_own_workflows`), and records everything in the lock.

## Filling a file in

`split_template` reads the [setting lines](setting-lines.md). `chosen_settings` checks what the
repository set, and `render` fills it in. `pinned` puts the versions of actions in, and
`with_note` adds the comment that says where the file comes from. A script keeps its first line,
and a rule its frontmatter.

## Comparing

`Plan.replaced` holds the files that are there and that `sync` did not write. For each one,
`show_comparison` prints the difference:

- For a workflow, `behaviors` lists what each version does. It works on `leaves`, a small reader
  for the YAML that workflows use, because Python has none.
- For a template, `outline` lists the sections or fields.
- For everything but a workflow, the whole difference follows.

It then looks for lines in the repository that name the old file, with `git grep`.

`Plan.key` is a hash of what is there and what would replace it. `sync` computes it again, so it
fits only while neither has changed. It is empty when only files of helen's own would change.

## The settings of Claude Code

`ClaudeSettings` reads `.claude/settings.json`, follows it when it is a link, and finds the
entries that run a file. `has` says whether a file runs on an event for each tool, `add` puts an
entry in, and `drop` takes it out. `write` keeps the indentation and writes only when something
changed.

## Checking

`cmd_check` collects a line for each problem and changes nothing. For each kind with a table it
adds `Managed.problems`: edited files, a table that changed since the last `sync`, versions that
are not in the lock, and hooks that nothing runs. It uses no network, so it cannot say that there
is a newer version.

See also: [developing helen](developing.md) · [inside helen](00-INDEX.md)
