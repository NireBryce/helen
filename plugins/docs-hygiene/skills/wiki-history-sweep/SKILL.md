---
name: wiki-history-sweep
description: Moves the story of a solved problem off a wiki page into a history page beside it, and finds the pages that need it.
when_to_use: A wiki page carries the story of a problem that is fully solved, a replaced design or a finished checklist, or asked to sweep the wiki for history.
---

# Moving solved history off a wiki page

**Form:** procedure

## Applies to

Use this skill when a wiki page tells the story of something that is fully settled: a
fixed failure, a plan that was replaced, a design that is gone, a finished item of a
checklist. The result still matters, and how it came about no longer helps anybody to use
what is there now. Use it for a sweep of the whole wiki, or when such a section is in the
way of an edit.

Do not use it for:

- a page that only has too many words; use skill `trim-docs`, which moves nothing;
- a page with facts that are out of date; use skill `docs-sync`;
- a section about something that works that way today, however old it is.

## Why this exists

A page gets more of these stories over time, because each one was worth writing when it
happened. The reader who wants to know how something works then reads all of them first. No
check asks for such a story to be moved, so it stays until somebody decides to move it.

## The test

> Does a reader need this paragraph to understand how it works **now**, or only to
> understand how it came to be?

**Only the second kind moves.** When in doubt, it stays. A section can be full of dates and
past tense and still explain the present, because a rule is often taught through the story
of its discovery. These stay, though they read like history:

- a section that says what to change if something else changes;
- a bug that is still open, in this project or in one that it depends on;
- a trap that somebody can still walk into, such as a place where a thing used to be.

**A reason to stay can end.** A section that explained a setting becomes history when the
setting is removed, and its words stay the same. Only the code or the configuration as it
is now shows that, so read it.

## Before you start

- `<repo>` is the checkout that holds the wiki, and `<skill>` is the directory that holds
  this file. Read whichever of these exists, and follow it where it differs from this file.
  `<top>` is what `git -C <repo> rev-parse --show-toplevel` prints:

  - `<top>/.helen/skills/extensions/wiki-history-sweep.md`
  - `<top>/.agents/.helen/skills/extensions/wiki-history-sweep.md`

- Do all the work in a worktree (skill `use-a-worktree`).

## Steps

1. **Find candidates**, unless you know the section already:

   ```sh
   python3 <skill>/scripts/history_candidates.py --repo <repo> --min 5
   python3 <skill>/scripts/history_candidates.py --repo <repo> --page <page>
   ```

   It ranks sections by phrases in them, such as "superseded" or "used to", and changes
   nothing. Most of what it lists has to stay, so read each section before you move it.
   The text at the top of the script says what the scores mean, and which settings say
   where the wiki is.

2. **Read each candidate, and apply the test.** Try to name what works that way today and
   needs this section. If you can, it stays. Look at the code or the configuration, and not
   only at the page.

3. **Choose where it goes.** That is `<page>-history.md` beside the page, unless the
   repository has another rule. When the script says `no page of its own`, or a section
   belongs to several pages, ask the user.

4. **Move the text as it is.** Make a new history page with skill `new-wiki-page`. Do not
   shorten the story while you move it: a reviewer has to see that nothing was lost. Correct
   relative links, because a link that worked in one place can break in another.

5. **Leave one or two sentences and a link** on the page, with the result and what still
   holds because of it. A link alone makes the reader open the history to learn whether it
   matters.

6. **Update what goes with the two pages**: date lines, tables of contents, the short
   version of the page if it has one, and links to the heading that moved. Search the
   repository for `#<anchor>`.

7. **Run the wiki's checks**, and run the script again with `--page`. The section that moved
   is no longer in its list.

## If something fails

- **A link to the old heading breaks.** Point it at the history page if it is about the
  story, and at the page if it is about the present.
- **The table of contents no longer matches.** Run the tool that makes it, only on the pages
  that you changed.
- **The script lists nothing.** Check that `wiki` in its settings names the right folder, and
  try `--min 1`.

_Version: 1_
_Last modified: 2026-12-27_
