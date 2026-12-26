# Setting lines

_Last modified: 2026-12-26_

The files in `actions/workflows/`, `templates/`, `hooks/` and `rules/` have lines that start
with `#: `. They tell `helen.py` how to fill the file in, and are not written. This page
explains each one. A file that a repository lists in a `.toml` file of its own can use them
too.

## Contents

- [The lines](#the-lines)
- [Where a value goes](#where-a-value-goes)
- [What a value may be](#what-a-value-may-be)
- [An example](#an-example)

## The lines

| Line | Meaning |
| --- | --- |
| `#: about: <text>` | what the file is for. `list` prints it |
| `#: path: <path>` | where the file goes, from the top of the repository. A template needs it. The others have a usual place |
| `#: on: <event> [<tools>] [<seconds>]` | for a hook: the event of Claude Code, the tools it is for, and its time limit. A file can have several |
| `#: <name> = <default>` | a setting, as TOML. An empty default, `""` or `[]`, means that the repository has to set it |
| `#: text <name> = <default>` | a setting for free text. It may stay empty |
| `#: if <name>` up to `#: end` | the lines between are written only when the setting is not empty and not `false`. These do not nest |
| `#: needs: <text>` | something that a person has to do. `sync` prints it as `left to do`. Inside `#: if` it counts only with that setting |

Each line starts at the left edge, also inside YAML that is indented.

## Where a value goes

`@name@` stands for the value of a setting:

- As the whole value of a YAML key, without quotes, it is written as JSON:
  `description: @description@` becomes `description: "It is broken."`.
- Inside a line, a text is put there as it is. A list or `true` is written as JSON.
- A `text` setting with several lines gets the indentation of its line.
- `@name@` with a name that is no setting stays as it is.

In a hook of several files, a setting belongs to the file that has its line. The repository
writes all of them in one table.

`uses: owner/name@helen` in a workflow is not a setting. It gets the commit and the version from
the pins.

## What a value may be

A plain setting takes letters, digits, spaces and the signs `. : / , * _ + -`, because it can
end up in YAML and in a shell. A `text` setting takes everything that can be printed, except
`${{` and `-->`. In a list, no item is empty. A value of another type than the default is
refused.

## An example

A workflow in helen:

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

With `branch = "main"` in `[actions.nightly]`, the repository gets the lines from `name:` on,
with the two values in place. `loud` is `false`, so nothing is said about a channel. Without
`branch`, `sync` stops, and says that the table has to set it.

See also: [adding one](adding-a-shared-file.md) · [how `helen.py`
works](how-helen-py-works.md#filling-a-file-in)
