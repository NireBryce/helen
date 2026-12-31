# Setting lines

_Last modified: 2026-12-28_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

The workflows, templates, hooks, rules and checks in helen contain lines that start with
`#: `. `helen.py` reads these lines when it copies a file, and leaves them out of the copy.
They declare the settings of the file, its path, and when a hook runs. You can also use them
in files that you list in a [TOML file of your
own](../../book/src/config.md#source--pathtofiletoml).

## Contents

- [The lines](#the-lines)
- [Placeholders](#placeholders)
- [Allowed values](#allowed-values)
- [Example](#example)

## The lines

`helen.py` reads these setting lines:

| Line | Meaning |
| --- | --- |
| `#: about: <text>` | a description of the file, which `list` prints |
| `#: path: <path>` | the path of the copy, from the top of the repository. A template needs this line. Other files have a default path |
| `#: on: <event> [<tools>] [<seconds>]` | when Claude Code runs this hook: the event, the tools, and the time limit. A file can have several of these lines |
| `#: <name> = <default>` | a setting and its default, written as TOML. If the default is `""` or `[]`, the repository has to set a value |
| `#: text <name> = <default>` | a setting that accepts any text. If the default is `""` or `[]`, it can stay empty. If not, a repository cannot set it to an empty value |
| `#: if <name>` … `#: end` | the lines in between are copied only if the setting `<name>` is not empty and not `false`. You cannot put one `#: if` inside another |
| `#: needs: <text>` | something that a person has to do. `sync` prints it as `left to do`. Between `#: if` and `#: end`, it is printed only if the setting is on |

Start each line in the first column, also where the YAML around it is indented.

## Placeholders

Write `@name@` where the value of the setting `name` should go.

- If the placeholder is the whole value of a YAML key and has no quotes, helen writes
  the value as JSON. `description: @description@` becomes
  `description: "It is broken."`.
- Anywhere else, helen inserts text as it is, and writes a list, `true` or `false` as
  JSON.
- If the value of a `text` setting has several lines, helen indents each one like the
  line with the placeholder.
- If there is no setting with that name, helen leaves `@name@` in the file.

All the scripts of a hook take their settings from the same table in `config.toml`.
Declare each setting in the script that uses it.

`uses: owner/name@helen` in a workflow is not a placeholder. helen replaces `@helen`
with the commit from `managed-files/actions/pins.toml`.

## Allowed values

`helen.py` refuses a value in `config.toml` that breaks one of these rules:

- An ordinary setting accepts letters, digits, spaces and `. : / , * _ + -`, because its
  value can end up in a shell command.
- A `text` setting accepts all printable characters, but not the sequences `${{` and
  `-->`.
- An item of a list cannot be empty.
- The value has to have the same type as the default.

## Example

This is a workflow in helen:

```yaml
#: about: runs the slow tests at night
#: cron = "0 3 * * *"
#: branch = ""
#: loud = false
#: if loud
#: needs: a channel for the messages
#: end
name: nightly
on:
  schedule:
    - cron: '@cron@'
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@helen
        with:
          ref: '@branch@'
```

- If a repository sets `branch = "main"` in `[actions.nightly]`, helen writes the file
  from the line `name:` on, with `0 3 * * *` and `main` in place of the placeholders. Above
  it, helen adds two lines of comment that say where to change the file.
- The setting `loud` is `false` by default, so `sync` does not print the `#: needs:`
  line.
- If the repository does not set `branch`, `sync` stops with
  ``[actions.nightly] has to set `branch` ``.

See also: [adding a file](adding-a-shared-file.md) · [how `helen.py`
works](how-helen-py-works.md#filling-in-the-settings)
