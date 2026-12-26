# helen wiki

_Last modified: 2026-12-26_

_An LLM (Claude, through Claude Code) wrote this wiki and the book. Mistakes can slip
through: where a page and the code disagree, the code is right._

This wiki is for somebody who brings helen into a repository that has skills already, or who
changes helen. It holds what is too long for the other two places:

- The [book](../book/src/introduction.md) is the manual for using helen: a walk-through, and
  every command, setting and message.
- [`AGENTS.md`](../AGENTS.md) has the rules for each change to helen. Agents load it by
  themselves.

## Contents

- [Start here by task](#start-here-by-task)
- [Folders](#folders)
- [Why links and not a second copy](#why-links-and-not-a-second-copy)

## Start here by task

| Task | Read |
| --- | --- |
| See what helen does, on a small example | the book's [walk-through](../book/src/walkthrough.md) |
| Bring helen into a repository that has skills, hooks or workflows | [guides/adopting-helen.md](guides/adopting-helen.md) |
| Say what is true only in one repository | [guides/writing-an-extension.md](guides/writing-an-extension.md) |
| Correct something that helen wrote into a repository | [guides/changing-a-shared-file.md](guides/changing-a-shared-file.md) |
| Look up a command, a setting or a message | the book's [commands](../book/src/commands.md), [config folder](../book/src/config.md) or [messages](../book/src/troubleshooting.md) |
| Add a skill to helen, or move one here | [internals/adding-a-skill.md](internals/adding-a-skill.md) |
| Add a workflow, template, hook or rule to helen | [internals/adding-a-shared-file.md](internals/adding-a-shared-file.md) |
| Understand the lines that start with `#:` | [internals/setting-lines.md](internals/setting-lines.md) |
| Write or change a script of a skill | [internals/writing-a-script.md](internals/writing-a-script.md) |
| Find the code for something that `helen.py` does | [internals/how-helen-py-works.md](internals/how-helen-py-works.md) |
| Run the tests, and see what CI runs | [internals/developing.md](internals/developing.md) |
| See why helen works the way it does | [internals/design-notes.md](internals/design-notes.md) |
| See which mistakes were made before | [internals/lessons-learned.md](internals/lessons-learned.md) |
| See what helen cannot do yet | [internals/known-limits.md](internals/known-limits.md) |
| Add or change a page here or in the book | [meta/styleguide.md](meta/styleguide.md) |
| Look up a term | [concepts/recent.md](concepts/recent.md), then [concepts/glossary.md](concepts/glossary.md) |

## Folders

- [guides/](guides/00-INDEX.md) is for people and agents who use helen in a repository.
- [internals/](internals/00-INDEX.md) is for those who change helen.
- [meta/](meta/00-INDEX.md) has the rules for the wiki and the book, and what checks them.
- [concepts/](concepts/recent.md) defines the terms that helen made up.

## Why links and not a second copy

A fact that is written in two places is corrected in one of them. So a page here links to the
file that holds a fact, such as a script's own description or `AGENTS.md`, and does not repeat
it. The [style guide](meta/styleguide.md#link-and-do-not-repeat) has the exceptions, and what
guards each one.
