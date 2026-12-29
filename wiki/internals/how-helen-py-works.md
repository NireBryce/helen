# How `helen.py` works

_Last modified: 2026-12-29_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page says which functions of `scripts/helen.py` do what, so that you can find the
code to change. The text at the top of the file describes the behavior of each command.
The script is a single file because `sync` copies it into other repositories.

## Contents

- [Commands](#commands)
- [Reading a repository](#reading-a-repository)
- [Copying skills](#copying-skills)
- [Copying the other files](#copying-the-other-files)
- [Filling in the settings](#filling-in-the-settings)
- [Comparing](#comparing)
- [The settings of Claude Code](#the-settings-of-claude-code)
- [Checking](#checking)

## Commands

`main` reads the command line. It also removes the environment variables that git sets
for a hook, because they would make each `git` command act on the wrong repository.

`list`, `add`, `sync` and `check` handle the skills. `check` also checks the other files,
and `sync --all` also updates them. `actions`, `templates`, `hooks`, `rules` and `checks`
share one set of functions, and `blocks` has [its own](compiling-blocks.md). The table `KINDS`
has a `Kind` object for each, with its table name, its folder in helen, the path of its copies,
and a function that finds such files in another repository. To support a new type of file, add
a `Kind`, and describe it in the book, because `tests/test_docs.py` fails without that.

## Reading a repository

A `Target` object represents the repository that helen works on. It reads `config.toml`
and `lock.json`.

- `written_files` returns the files that are in `skills/remote/`, and the copy of
  `helen.py`, with their hashes.
- `edited` compares those hashes with the lock file. It finds files that were changed,
  removed or added.
- `links` returns the links that should exist in `.agents/skills/`.
- `unseen` returns a message if Claude Code would not find some of the skills.

A `Managed` object represents one of the tables for workflows, templates, hooks, rules and
checks, and its lock file.

## Copying skills

`cmd_sync` calls `sync`, which does the following:

1. It refuses if a skill is both shared and local, or, without `--force`, if somebody
   edited a copy.
2. `check_links_free` refuses if something else is at the path of a link.
3. `fetch` clones helen at the commit in the lock file, or at the newest commit for
   `--update`. For `--from`, `local_source` uses the checkout that the user named.
4. `wanted_skills` refuses if helen does not have a listed skill, or if a skill contains a
   symlink.
5. Without `--force`, it refuses to replace something newer, which `older_than_here` and
   `newer_own_skills` find.
6. `replace_copies` deletes `skills/remote/`, and copies the skills and `helen.py`.
7. It writes the lock file, and `write_links` updates the links.

For `--all`, `cmd_sync` then calls `sync_kinds`. It runs the `helen.py` that `sync` has just
written, because an older copy may not know every table.

`cmd_add` adds a name to `config.toml` and then calls `sync`. `with_skill` edits the
text of the file with a regular expression, so it parses the text before and after the
edit to make sure that only the list changed. `cmd_add` passes its own changes to `sync`
as the function `prepare`. `sync` calls that function after step 5, when it can no
longer refuse.

## Copying the other files

`cmd_compare` and `cmd_write` both create a `Plan` object, so that `compare` and `sync`
always agree. The `Plan` contains the new text of each file, and the changes to files
that helen did not write.

`load_setup` reads the source and returns a `Setup` object, with the text and the path
of each file. It calls a different function for each form of `source`:

| `source` | Function |
| --- | --- |
| `"helen"` | `helen_setup` |
| `"owner/name"` | `repository_setup` |
| `"path/to/file.toml"` | `written_setup` |

`cmd_write` refuses in these cases:

- without `--force`, if somebody edited a copy, or if the source has an older version of
  helen;
- in `check_allowed`, if `--seen` has the wrong key, or if git could not restore a file that
  would be replaced.

It then calls `remove_unlisted`, `write_files` and `write_lock`. For workflows,
`pin_own_workflows` also sets the versions of the actions in the repository's
own workflows, unless `pins` is `false`.

## Filling in the settings

`split_template` separates the [setting lines](setting-lines.md) from the rest of a
file. `chosen_settings` checks the values from `config.toml`, and `render` puts them in
place of the placeholders. `pinned` sets the version of each action. `with_note` adds a
comment that names the source of the file.

## Comparing

`Plan.replaced` lists the files that exist and that helen did not write.
`show_comparison` prints the differences for each of them:

- For a workflow, `behaviors` returns one line for each trigger, permission, secret,
  job, action and command. It uses `leaves`, a small parser for common YAML, because
  Python's standard library has none.
- For a template, `outline` returns the sections or the form fields.
- For all but workflows, `show_comparison` also prints a diff.

It then runs `git grep` to find lines in the repository that mention the replaced file.

After that, `cmd_compare` prints the versions that would change in the repository's own
workflows, the entries that would be added to the settings of Claude Code, and `Plan.notes`,
such as a rule of the repository that has the name of a shared one.

`Plan.rewritten` and `Plan.removed` list the files that helen wrote before and that `sync`
would change or remove. `cmd_compare` prints them too, and they need no key.

`Plan.key` returns the key for `--seen`, a hash of the old and the new content. It
returns an empty string if no confirmation is needed.

## The settings of Claude Code

A `ClaudeSettings` object represents `.claude/settings.json`. `has` checks whether a
hook has an entry, `add` adds one, and `drop` removes it. `write` keeps the indentation
of the file, and does not write the file if nothing changed. `all_off` says whether
`disableAllHooks` turns every hook off, for `check` and `sync`.

## Checking

`cmd_check` collects a list of problems and prints them. It gets the problems with
the other files from `Managed.problems`. `cmd_verify` is the `check` of a single table,
such as `hooks check`.

See also: [developing helen](developing.md) · [changing helen](00-INDEX.md)
