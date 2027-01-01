# Commands

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

All commands belong to one script, `helen.py`. In your repository, run the copy that
`sync` wrote: `python3 .helen/helen.py <command>`. In a helen checkout, run
`python3 scripts/helen.py <command>`.

## For the skills

These commands of `helen.py` copy and check skills:

| Command | What it does | Files it writes |
| --- | --- | --- |
| `list` | prints the name, the path and the description of each skill. It works only in a helen checkout | none |
| `sync` | copies the skills listed in `config.toml`, and links them into `.agents/skills/`. It also links `.claude/skills` to that folder, if nothing is at that path | `skills/remote/`, `helen.py`, `lock.json` and the links |
| `add <skill>` | adds a skill to the list in `config.toml`, removes your repository's skill of the same name from `.agents/skills/` or `skills/local/`, and runs `sync` | `config.toml`, and the files that `sync` writes |
| `check` | reports each problem with the copies, the links, the extensions, and your workflows, templates, hooks, rules, checks and portals from helen. It also prints the open [findings](portals.md#when-your-text-and-helens-differ) about portals, which are no problem | none |

`add` keeps the rest of `config.toml` as it is, comments included. It refuses to remove a
skill of yours if the skill has uncommitted changes, or if it can be
[newer](how-it-works.md#versions) than helen's. When `add` refuses, it has not changed
anything.

## For workflows, templates, hooks, rules and checks

Workflows, templates, hooks, rules and checks each have four commands. In this table,
`<kind>` is `actions`, `templates`, `hooks`, `rules` or `checks`:

| Command | What it does | Files it writes |
| --- | --- | --- |
| `<kind> list` | prints helen's files of that kind, with their settings and defaults. It works only in a helen checkout | none |
| `<kind> compare` | prints what `sync` would change. For files that helen did not write, it also prints a key to confirm the change | none |
| `<kind> sync` | writes the files listed in `config.toml`, and deletes files that it wrote before and that are no longer listed | the files, and the lock file of that kind |
| `<kind> check` | does the part of `helen.py check` that is about that kind | none |

`compare` prints this for a file that `sync` would replace:

- For a workflow, it lists the behavior that only the old one or only the new one has:
  when it starts, its permissions, secrets, commands and so on. It also lists each
  action whose version would change.
- For a template, it lists the sections, notes and fields that differ, and then prints a
  diff.
- For a hook, it prints a diff, and each entry that `sync` would add to your settings of
  Claude Code.
- For a rule, it prints a diff. It also names each rule of yours that has the same name
  as a shared one.
- For a check, it prints a diff. It also names each file elsewhere in your repository that
  has the same name as a shared one.

For every kind, it also lists each line in your repository that mentions the name of a file
that `sync` would replace.

For a file that helen wrote before, `compare` prints a diff if `sync` would change it, and
its name if `sync` would remove it. Such a change needs no key.

`compare` can miss behavior of a workflow, because it reads only the text and knows only
common YAML. Read the old workflow yourself before you replace it.

## For portals

`portals` has the four commands of the other kinds, and one more. They compile
[`AGENTS.md`](portals.md) from several files, so they differ in these points:

| Command | What it does | Files it writes |
| --- | --- | --- |
| `portals list` | prints helen's portals, with their settings and the names of their rules. It works only in a helen checkout | none |
| `portals compare` | prints the change to `AGENTS.md`, each passage that would be lost, and each new finding. If helen did not write the file, it also prints a key | none |
| `portals sync` | copies the shared portals and compiles `AGENTS.md`. If the list `agents` is empty, it leaves `AGENTS.md` as it is, and deletes the shared copies | `AGENTS.md`, `portals/shared/` and `portals-lock.json`. The first time, also `portals/local/` |
| `portals check` | does the part of `helen.py check` that is about portals | none |
| `portals decide <name> <choice>` | settles a finding, and compiles `AGENTS.md` again. The choices are `take-helen`, `to-helen`, `local` and `setting` | `AGENTS.md` and `portals-lock.json`. For `take-helen` and `setting`, it deletes the local file |

## Options

This table lists the options of `helen.py`, and the commands that accept each one:

| Option | Commands | Meaning |
| --- | --- | --- |
| `--repo DIR` | all but `list` | the repository to work on. The default is the one that contains the current directory. `check`, `<kind> compare` and `<kind> check` accept the option several times |
| `--update` | `sync`, `add`, `compare` | copy from the newest commit of the source instead of the commit in the lock file |
| `--from DIR` | `sync`, `add`, `compare` | copy from a local checkout of the source, uncommitted changes included. If there are any, `check` fails until you sync from a commit |
| `--force` | `sync`, `add` | overwrite files that `sync` wrote and somebody edited, and replace what is [newer](how-it-works.md#versions). For `add`, this includes your own skill |
| `--all` | `sync` for the skills | also run `<kind> sync` for each kind that has a table in `config.toml`, with the same `--update` and `--force`. `--from` applies to the tables whose `source` is `"helen"`. If one of them refuses, the others still run, and the exit status is 1 |
| `--renamed` | `portals compare` and `portals sync` | confirm that your numbers of [skill steps](portals.md#change-a-step-of-a-skill) are those that the skill has now |
| `--seen KEY` | `<kind> sync` | confirm the change that `compare` printed with this key. Use the same `--update` and `--from` options for both commands |

## Network

`list`, `check` and `portals decide` do not use the network. `sync`, `add` and `compare` clone the source
every time, even when they copy from the commit in the lock file. They need no network
if you use `--from`, or if the source is a file in your repository.

## Exit status

`helen.py` ends with one of these exit statuses:

| Status | Meaning |
| --- | --- |
| 0 | the command succeeded. For `check`, there is no problem |
| 1 | helen refused, or `check` found a problem |
| 2 | the command line has a mistake |

[When helen refuses](troubleshooting.md) explains the messages.
