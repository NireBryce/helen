# Style guide for the docs

_Last modified: 2026-12-26_

This page has the rules for where a page goes and what it contains. How to write the
sentences is in [`AGENTS.md`](../../AGENTS.md), under "Writing plainly", and holds for every
file here.

## Contents

- [Where something goes](#where-something-goes)
- [What each wiki page has](#what-each-wiki-page-has)
- [What each chapter has](#what-each-chapter-has)
- [Link, and do not repeat](#link-and-do-not-repeat)
- [Facts](#facts)
- [What stays out](#what-stays-out)
- [Pages about the past](#pages-about-the-past)

## Where something goes

| Reader and question | Place |
| --- | --- |
| "What is helen, and is it for me?" | `README.md` |
| "How do I use it?", "what does this setting do?" | a chapter in `book/src/` |
| "In which order do I do this in my repository?" | `wiki/guides/` |
| "How does the code work, and how do I change it?" | `wiki/internals/` |
| "What does an agent have to follow in every change?" | `AGENTS.md` |
| "How does this script behave in each case?" | the description at the top of the script |
| "What does this word mean?" | `wiki/concepts/` |

A new folder needs two or more pages for the same reader. It gets an index, `00-INDEX.md`, and
a link `README.md` to it, because GitHub shows that file. Link to the index and never to the
`README.md`.

## What each wiki page has

1. A title that says what the reader wants to do or know.
2. `_Last modified: YYYY-MM-DD_`, with the day on which its content changed. A corrected typing
   mistake does not count.
3. A short introduction: what the page is for, and for whom.
4. `## Contents`, which `factcheck fix-contents <page>` writes. The two pages of concepts have
   none.
5. A last line `See also:` with the way back to the index.

Names are in lower case with hyphens. A page is listed in the index of its folder.

A page of 1,000 words or more starts with a section `## Quick facts`, for a reader who comes
in the middle of a task. Splitting the page is often better.

## What each chapter has

A chapter is listed in `SUMMARY.md`. It has no date and no list of contents, because mdBook
makes the list of chapters from `SUMMARY.md`. Do not write a date into a chapter: a reader
of the manual wants what is true for their version.

The first chapters teach, and the ones under "Reference" are for looking up. A teaching chapter
links to the reference and does not copy a table from it.

## Link, and do not repeat

Link to the file that holds a fact. These are written twice on purpose, because a reader needs
them where they are, and each has a check:

| Written twice | Checked by |
| --- | --- |
| the settings of the scripts, and of workflows, templates and hooks, in the book | `tests/test_docs.py`, by name, and by default when that is written as a value. It does not compare the meaning |
| the messages of `helen.py`, in the book | `tests/test_docs.py`, by text |
| the output of commands, in the book | `tests/test_book.py` |
| the definition of a term, in `concepts/` | `tests/test_docs.py`, by its anchor |

Before you add another, find a check for it, or link.

## Facts

- Run a command before you write that it does something, `--help` included.
- Write a date in full. Do not write how many skills, tests or files there are: the next change
  makes it wrong.
- Say how you know something that you did not see. "GitHub documents" and "the tests show" are
  different claims.
- Skill `fact-hygiene` has more.

## What stays out

helen is public. Use made-up names in examples: `my-repo`, `acme/other`,
`user@example.com`. Say what a guard enforces, and not what got past it.

Do not say who uses helen, or which files they take. It changes without a change here.

## Pages about the past

A page says how something works now. The reason for a decision goes to
[design-notes.md](../internals/design-notes.md), and a mistake with its rule to
[lessons-learned.md](../internals/lessons-learned.md). Commit messages have the rest.

See also: [maintaining the docs](00-INDEX.md) · skills `new-wiki-page`, `docs-sync` and
`trim-docs`
