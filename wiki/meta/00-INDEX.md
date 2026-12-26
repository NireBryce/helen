# Maintaining the wiki and the book

_Last modified: 2026-12-26_

This folder has the rules for helen's docs, and says what checks them.

## Contents

- [Pages](#pages)
- [What checks the docs](#what-checks-the-docs)
- [Run the checks](#run-the-checks)
- [Change a chapter that a test runs](#change-a-chapter-that-a-test-runs)

## Pages

- [styleguide.md](styleguide.md) says where a page goes, what each one has, and when a fact
  may be written twice.
- [concepts/recent.md](../concepts/recent.md) and
  [concepts/glossary.md](../concepts/glossary.md) hold the terms. Skill `wiki-concepts` keeps
  them.

## What checks the docs

| Check | Finds |
| --- | --- |
| `tests/test_book.py` | a command in the book that prints something else than the chapter shows |
| `tests/test_docs.py` | a skill, setting, option or command that the reference lacks, or a quoted message that `helen.py` does not have; a page or chapter that no index lists; a concept whose anchor is gone |
| [factcheck](https://github.com/NireBryce/factcheck), by `.agents/factcheck` | a link, heading or path that does not exist; a page without its date or with a wrong list of contents; a lesson whose file is gone |

None of them reads a sentence and knows whether it is true. For that, use skill
`wiki-fact-check` on some pages, or `docs-audit-all` on all of them.

## Run the checks

```sh
python3 -m unittest tests.test_book tests.test_docs
factcheck check
```

`.github/workflows/check.yml` installs factcheck at one commit, and has the command. To move to
a newer one, change that commit, and compare the findings before and after.

`factcheck fix-contents <page>` writes the list under "Contents". Run it on the page that you
changed.

## Change a chapter that a test runs

The comment before a block says what the block is:

- `<!-- walkthrough: run -->` before a `console` block: commands, and what they print.
- `<!-- walkthrough: file PATH -->` before any block: the content of a file.

Every `console` block needs one, so that no output in the book is unchecked. For an example
that cannot run in a test, such as one that depends on GitHub, use a `text` or `sh` block. The
description at the top of `tests/test_book.py` has the rest, such as how it treats a commit.

When a message in `helen.py` changes, the test shows the new output beside the old one. Put it
into the chapter in the same commit.

Look at the book as a site with `mdbook serve book`. Nothing publishes it.

See also: [the wiki's index](../00-INDEX.md)
