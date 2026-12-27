---
name: new-wiki-page
description: Creates a wiki page in the right place, in the wiki's own form, and links it from where readers will look.
when_to_use: Creating any new page in a repository's wiki or docs folder, such as a topic page, a how-to, a runbook or an index.
---

# Creating a wiki page

**Form:** procedure

## Applies to

Use this skill when you create a page in a repository's wiki, or in the folder that it
uses as one.

Do not use it for:

- correcting facts on a page that exists; use skill `docs-sync`;
- making a page shorter; use skill `trim-docs`;
- moving the story of a solved problem off a page; use skill `wiki-history-sweep`, which
  comes back here for the form of the new page.

## Why this exists

A page that nothing links to is never found. A page without the parts that the others
have, such as a date line or a table of contents, fails the wiki's checks or looks
abandoned.

## Before you start

- `<repo>` is the checkout that holds the wiki. Read whichever of these exists, and
  follow it where it differs from this file. `<top>` is what `git -C <repo> rev-parse
  --show-toplevel` prints:

  - `<top>/.helen/skills/extensions/new-wiki-page.md`
  - `<top>/.agents/.helen/skills/extensions/new-wiki-page.md`

  If neither exists, look for a style guide in the wiki, and in `AGENTS.md` or
  `CLAUDE.md`. Without one, take the form from two pages that are like the new one.
- Do all the work in a worktree (skill `use-a-worktree`).

## Steps

1. **Check that the page does not exist**, under another name or as a section of another
   page. Search the wiki for the words that a reader would use. Extending a page is often
   better than a second one about the same thing.

2. **Choose the name and the place.** Name it like its neighbors, which is most often
   lower case with hyphens. Decide now which pages will link to it. A new folder needs an
   index page, and a link from the index above it.

3. **Write the parts that every page has**, in the order that the other pages use: the
   title, a date line with today's date in full if the wiki has one, a short introduction
   that says what the page is for, and a table of contents if the wiki has them. When a
   tool makes one of these, run it on the new page only. On all pages, it can also add the
   part to pages that are meant to have none.

4. **Decide whether the page needs a short version**, if the wiki has those. Add it only to
   a page that is long enough to need it. Do not add an empty one "for later", because no
   check reports that it is empty. Link the page and its short version to each other.

5. **Link it, in the same change**: from the index, and from each page that a reader would
   come from. When it takes over text from another page, leave a sentence and a link
   there, and not a second copy.

6. **Update what lists or describes pages**: generated tables, by running what generates
   them, and a glossary, when the page brings a new term.

7. **Run the wiki's checks.** Expect no finding for the new page. The checks cover only the
   form of the page. To check its facts, compare each claim with the code (skill
   `fact-hygiene`).

## If something fails

- **A check reports a page that you did not touch.** A tool ran on more than the new page.
  Restore the others, and run it on the new one only.
- **A generated table is stale after the commit.** It may be made from the history of git,
  which has the page only now. Run what generates it again, and commit the result.
- **A link to a heading does not work.** GitHub makes the anchor from the text of the
  heading. Copy it from the page as GitHub shows it, or from a check that resolves links.

_Version: 1_
_Last modified: 2026-12-27_
