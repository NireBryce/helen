# Maintaining the wiki and the book

_Last modified: 2026-12-28_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page describes the checks on helen's documentation and how to run them. The rules
for writing it are in the [style guide](styleguide.md).

## Contents

- [Pages](#pages)
- [What checks the docs](#what-checks-the-docs)
- [Run the checks](#run-the-checks)
- [Change a chapter that a test runs](#change-a-chapter-that-a-test-runs)

## Pages

- [styleguide.md](styleguide.md) says where to put a page, what every page contains, and
  how to check its wording.
- [language-examples.md](language-examples.md) shows passages before and after they were
  rewritten in plain prose.
- [concepts/recent.md](../concepts/recent.md) and
  [concepts/glossary.md](../concepts/glossary.md) define helen's terms. The skill
  `wiki-concepts` says how to add an entry.

## What checks the docs

CI runs these checks on the docs:

| Check | What it reports |
| --- | --- |
| `tests/test_book.py` | a command in the book whose output differs from the text |
| `tests/test_docs.py` | a skill, setting, command or option that is missing from the book; a default in the book that differs from the code; a message in the book that is not in `helen.py`; a page or chapter that is missing from its index; a definition whose `Anchor` is no longer in the files under `Where`; a table whose rows were joined into lines of text; a section that begins with a table, a block of code or a numbered list |
| [factcheck](https://github.com/NireBryce/factcheck), configured in `.agents/factcheck` | a link to a file or heading that does not exist; a wiki page without a date, or with a wrong table of contents; a wiki page of 1,000 words or more without `## Quick facts`; a lesson that names a file that does not exist; a citation of a lesson that does not exist |

These checks cannot tell whether a sentence is true or easy to understand. To check the
facts, use the skill `wiki-fact-check` for some pages or `docs-audit-all` for all of
them. To check the wording, follow the skill `plain-prose`.

## Run the checks

These commands run the checks on the docs:

```sh
python3 -m unittest tests.test_book tests.test_docs
scripts/factcheck.sh
```

CI installs factcheck from a fixed commit. The command is in
`.github/workflows/check.yml`. You do not have to install factcheck: `scripts/factcheck.sh`
runs that commit with the first of `nix`, `uvx` and `pipx` that you have. With Nix, it runs
the `factcheck` input of `nix/flake.nix`, and `nix develop path:nix` also puts it on your
`PATH`. Before you change that commit, run both versions and compare their output: a new
version can also stop reporting something. Change `nix/flake.nix` and `nix/flake.lock` to the
same commit.

`scripts/factcheck.sh fix-contents <page>` writes the table of contents of a page. Run it
only on the page that you changed.

## Change a chapter that a test runs

`tests/test_book.py` runs every chapter that has these comments. Each comment describes
the block below it:

- `<!-- walkthrough: run -->` marks a `console` block with commands and their output.
- `<!-- walkthrough: file PATH -->` marks the content of the file `PATH`.

The test fails if a `console` block has no comment. For an example that a test cannot
run, such as one that needs GitHub, use a `text` or `sh` block. The text at the top of
`tests/test_book.py` explains the details.

When you change a message in `helen.py`, the test prints the new output next to the old.
Update the chapter in the same commit.

To preview the book, install [mdBook](https://rust-lang.github.io/mdBook/) and run
`mdbook serve book`. The book is not published as a website.

See also: [the wiki's index](../00-INDEX.md)
