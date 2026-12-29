# Style guide for the docs

_Last modified: 2026-12-29_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page says where to put a page of the wiki or the book, what it has to contain, and
how to check its wording. The rules for wording are in [`AGENTS.md`](../../AGENTS.md),
under "Writing plainly".

## Contents

- [Where a page goes](#where-a-page-goes)
- [Parts of a wiki page](#parts-of-a-wiki-page)
- [Parts of a chapter](#parts-of-a-chapter)
- [The notice](#the-notice)
- [Read it through](#read-it-through)
- [Link, and do not repeat](#link-and-do-not-repeat)
- [Facts](#facts)
- [What to leave out](#what-to-leave-out)

## Where a page goes

The purpose of a page decides where it goes:

| The reader wants to | Where to write it |
| --- | --- |
| decide whether to use helen | `README.md` |
| learn helen, or look up a command, a setting or a message | a chapter in `book/src/` |
| follow steps for a larger task in their own repository | `wiki/guides/` |
| understand or change helen's code | `wiki/internals/` |
| know the rules for every change to helen | `AGENTS.md` |
| know every detail of one script | the text at the top of the script |
| look up a term | `wiki/concepts/` |

Create a new folder only for two or more pages with the same readers. Give it an index
named `00-INDEX.md`, and a link `README.md` that points to the index, because GitHub
shows a `README.md` when somebody opens a folder. In links, use `00-INDEX.md`.

## Parts of a wiki page

A wiki page has these parts, in this order:

1. The title.
2. `_Last modified: YYYY-MM-DD_`, with the date of the last change to the content. Do
   not change it for a corrected typo.
3. The notice that an LLM wrote the page ("The notice").
4. An introduction that says what the page is for.
5. `## Contents`, written by `factcheck fix-contents <page>`. The two pages in
   `concepts/` do not have it.
6. The sections.
7. A line `See also:` that links back to the index.

Use lower case and hyphens in file names. Add the page to the index of its folder.

If a page has 1,000 words or more without the notice, split it, or start it with a
section `## Quick facts` for readers who are in the middle of a task.

## Parts of a chapter

Add a new chapter to `SUMMARY.md`. A chapter has no date line and no table of contents,
because mdBook builds the contents of the book from `SUMMARY.md`. The notice comes after its
title.

Do not write dates in a chapter. They tell a reader about the past, and a manual
describes how helen works.

The first chapters teach by example. The chapters under "Reference" list everything.
Link from the first kind to the second, and do not copy tables between them.

## The notice

The README, each chapter and each wiki page say at the top that an LLM wrote them. The text
is in `.agents/blocks/`: `llm-notice.md` for pages, and `llm-notice-full.md` for the README.
It is a block quote with a horizontal line under it, to separate it from the introduction.
To add it to a page, write these two lines, and run `factcheck fix-portals <page>`:

```md
<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->
<!-- /block:llm-notice -->
```

To change the text, edit the file in `.agents/blocks/`, and run `factcheck fix-portals` on
all pages. `tests/test_docs.py` finds a page without the notice, and `factcheck check` finds
one with another text. Skills, rules and templates do not have it, because other repositories
copy them, and an agent reads them again for each task.

## Read it through

Follow the skill
[`plain-prose`](../../plugins/docs-hygiene/skills/plain-prose/SKILL.md) before you commit
a page. It has the steps for the read-through, and the most common problems with an
example of each. [Language examples](language-examples.md) has longer ones.

## Link, and do not repeat

Link to the file that states a fact. These facts are repeated in the docs, because
readers need them there. Each has a check that finds a difference:

| Repeated fact | Check |
| --- | --- |
| the settings of scripts, workflows, templates, hooks and checks, in the book | `tests/test_docs.py` compares the names and the defaults, but not the descriptions |
| the messages of `helen.py`, in the book | `tests/test_docs.py` compares the text |
| the output of commands, in the book | `tests/test_book.py` compares the output |
| the definitions in `concepts/` | `tests/test_docs.py` looks for the `Anchor` of each entry in the files under `Where` |

Before you repeat another fact, add a check for it.

## Facts

- Run a command before you write what it does. This includes `--help`.
- Write dates in full, such as 2026-12-26.
- Do not write how many skills, tests or files there are. The number is wrong after the
  next change.
- If you did not see something yourself, name your source, as in "GitHub's documentation
  says".
- The skill `fact-hygiene` has more rules for facts.

## What to leave out

Leave these things out of every page:

- **Real names.** helen is public, so use invented names in examples, such as `my-repo`,
  `acme/other` and `user@example.com`.
- **Ways around a guard.** Describe what a guard enforces. Do not describe commands that
  it missed.
- **Who uses helen.** Such a list becomes wrong without any change in helen.
- **History.** Describe how something works today. Put the reason for a decision in
  [design-notes.md](../internals/design-notes.md), and a mistake with its rule in
  [lessons-learned.md](../internals/lessons-learned.md).

See also: [maintaining the docs](00-INDEX.md) · skills `new-wiki-page`, `docs-sync` and
`trim-docs`
