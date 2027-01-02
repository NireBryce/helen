# helen wiki

_Last modified: 2026-12-31_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This wiki has guides for adding helen to a repository, and pages for people and agents
who change helen. Two other places hold the rest of the documentation:

- The [book](../book/src/introduction.md) is the manual. It has a walk-through, and a
  reference for every command, setting and message.
- [`AGENTS.md`](../AGENTS.md) has the rules for changing helen. Coding agents load it
  when they start.

Where a page and the code disagree, trust the code.

## Contents

- [Start here by task](#start-here-by-task)
- [Folders](#folders)
- [Why pages link instead of repeating](#why-pages-link-instead-of-repeating)

## Start here by task

Find your task in this table, and read the page next to it:

| Task | Read |
| --- | --- |
| See what helen does, on a small example | the book's [walk-through](../book/src/walkthrough.md) |
| Add helen to a repository that already has skills, hooks or workflows | [guides/adopting-helen.md](guides/adopting-helen.md) |
| Write down what is true only for your repository | [guides/writing-an-extension.md](guides/writing-an-extension.md) |
| Correct a mistake in a file that helen wrote | [guides/changing-a-shared-file.md](guides/changing-a-shared-file.md) |
| Compile an `AGENTS.md` from shared and local passages | the book's chapter on [portals](../book/src/portals.md) |
| Compile a shared skill with your extension | [compiling a skill](../book/src/portals.md#compile-a-skill-with-its-extension), and [how it works](internals/compiling-portals.md#compiling-a-skill) |
| Keep a page of mistakes and the rules that prevent them | [guides/keeping-a-lessons-page.md](guides/keeping-a-lessons-page.md) |
| Merge somebody else's pull request, with credit for them | [guides/merging-a-contribution.md](guides/merging-a-contribution.md) |
| Look up a command, a setting or a message | the book's chapters on [commands](../book/src/commands.md), [the config folder](../book/src/config.md) and [messages](../book/src/troubleshooting.md) |
| Add a skill to helen, or move one from another repository | [internals/adding-a-skill.md](internals/adding-a-skill.md) |
| Add a workflow, a template, a hook, a rule, a check or a portal to helen | [internals/adding-a-shared-file.md](internals/adding-a-shared-file.md) |
| Understand the lines that start with `#:` | [internals/setting-lines.md](internals/setting-lines.md) |
| Write or change a script of a skill | [internals/writing-a-script.md](internals/writing-a-script.md) |
| Change `git-guard`, or find out why it asked | [internals/git-guard.md](internals/git-guard.md) |
| Find a function in `helen.py` | [internals/how-helen-py-works.md](internals/how-helen-py-works.md) |
| Run the tests (`python3 scripts/tests.py`), or see what CI runs | [internals/developing.md](internals/developing.md) |
| Find the reason for a design decision | [internals/design-notes.md](internals/design-notes.md) |
| Avoid mistakes that were made before | [internals/lessons-learned.md](internals/lessons-learned.md) |
| Check whether a problem is already known | [internals/known-limits.md](internals/known-limits.md) |
| Add or change a page in the wiki or the book | [meta/styleguide.md](meta/styleguide.md) |
| Make a text easier to read | the skill [`plain-prose`](../.agents/skills/plain-prose/SKILL.md), then [meta/language-examples.md](meta/language-examples.md) |
| Look up a term | [concepts/recent.md](concepts/recent.md), then [concepts/glossary.md](concepts/glossary.md) |

## Folders

- [guides/](guides/00-INDEX.md) has guides for repositories that use helen.
- [internals/](internals/00-INDEX.md) has pages for changing helen.
- [meta/](meta/00-INDEX.md) has the rules for writing the wiki and the book, and
  describes the checks on both.
- [concepts/](concepts/recent.md) defines the terms that helen introduced.

## Why pages link instead of repeating

When two pages state the same fact, a correction often reaches only one of them. A page
here therefore links to the file that states a fact, such as `AGENTS.md` or the text at
the top of a script. The [style guide](meta/styleguide.md#link-and-do-not-repeat) lists
the exceptions, and the check that protects each one.
