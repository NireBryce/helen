---
name: wiki-concepts
description: Records new concepts on a page of recent concepts, moves old ones into a glossary, and has a small model check the entries when the user agrees to it.
when_to_use: A change introduces a new term, convention or mechanism, a check reports a problem with the concept pages, or asked whether the concept pages or the glossary are still right or complete.
---

# Keeping concept pages current

**Form:** reference

## Applies to

Use this skill when:

- a change introduces a term, convention or mechanism that a reader will meet without a
  definition, such as a new kind of line on a page, or a coined name for a rule. Add an
  entry in the same change;
- a check reports a problem with the concept pages;
- the user asks whether the concept pages or the glossary are still right, or complete.

Do not use it for a new page (skill `new-wiki-page`), for facts that a change made false
elsewhere (skill `docs-sync`), or for a name that only one file uses. That file defines it.

## Before you start

- `<repo>` is the checkout that holds the pages, and `<skill>` is the directory that holds
  this file. Read whichever of these exists, and follow it where it differs from this file.
  `<top>` is what `git -C <repo> rev-parse --show-toplevel` prints:

  - `<top>/.helen/skills/extensions/wiki-concepts.md`
  - `<top>/.agents/.helen/skills/extensions/wiki-concepts.md`

- `concepts.py` below is `python3 <skill>/scripts/concepts.py`, and each command takes
  `--repo <repo>`. The text at the top of the script says which pages it reads, and which
  settings change that.
- **A repository without these pages gets them only when the user wants them.** Then make
  both with skill `new-wiki-page`. Each has a line `## Entries`, and the recent page has
  `_Last swept for new concepts: YYYY-MM-DD_` above it. Put nothing after the last entry, such
  as a line `See also:`, because `rotate` moves it to the glossary as a part of that entry.

## The pages

The recent page lists the newest entries first, and has a limit on its words, so that
somebody can read all of it. What no longer fits moves to the glossary, which is
alphabetical and has no limit. An entry has this shape:

```md
### Term
_Introduced: YYYY-MM-DD · Checked: YYYY-MM-DD_

One short paragraph: what it is and why it exists.

Where: `path/that/carries/it`, `another/file`
Anchor: `literal text found in one Where file`
```

- `Introduced` is when the repository got the concept. Take it from git, and not from today: it
  is the date in the first line that this prints:
  `git -C <repo> log -S'<anchor>' --reverse --format='%cs %h'`.
- `Anchor` is text that names the concept itself, so that it disappears when the concept is
  renamed or removed.
- Do not copy a count or a value from the `Where` files (skill `fact-hygiene`).

## Adding a concept

1. Write the entry at the top of `## Entries` on the recent page, with `Checked` as today.
2. Run `concepts.py rotate`. It moves the oldest entries to the glossary when the page is
   over its limit, and prints what it moved.
3. Run the repository's checks on its docs.

## Before a small model runs

The two passes below have Haiku read a few lines for each entry. That uses the user's
subscription, so the user decides each time.

- **Run a pass only when the user's task includes it**: they asked for it, or for something
  that has it as a step, such as an audit of the docs. A check that says that entries are due
  is not a request. Say that a pass is due, and go on with your own task.
- **Ask which route to use**, unless the user has already said. Offer all three answers:

  | Route | Costs | Needs |
  | --- | --- | --- |
  | direct: the script calls `claude -p` | about 3,500 input tokens for each run | the `claude` command, with a subscription login |
  | subagents, which you start | about 45,000 input tokens for each run | a harness that has subagents |
  | not now | nothing | |

  The numbers were measured on 2026-12-05. A relevance pass has three runs, and a sweep has
  one.
- **When nobody can answer**, such as in a scheduled session, do not run it. Report that it
  is due. No pass runs in CI, and the script refuses the direct route there.

**The direct route:** pass `--direct`. The script ignores the variables that select an API key
or a cloud provider, and refuses a login of either kind, because they bill each use. When it
says that the login is an `oauth_token`, tell the user that the script cannot find out whose
subscription the token uses, and pass `--oauth-token` only on a yes. On any other refusal, stop
and tell the user. Do not change to the other route by yourself: they chose one, and the other
costs more.

**The route with subagents:**

1. Run the command with `--prompt`, and save what it prints to a file outside the checkout.
2. Start one subagent for each run, on Haiku, with nothing from your conversation. Give it
   the text, or the path of the file and the instruction to read that file, open no other, run
   no command, and answer only with the lines that the first paragraph asks for. The runs must
   not see each other's answers.
3. Save each answer to a file of its own, without changing it. When one is cut short, such as
   `KEEP <term>...`, start that run again.
4. Run the command again with `--replies <file> <file> <file>` and the same options. It prints
   the same report as the direct route.

In a harness where neither route works, use `concepts.py brief`: read what it prints, and
judge the entries yourself. You do not have to ask the user for that.

**Check each flag against the source before you edit.** The model sees a few lines of each
file. It can flag a correct entry, and it can keep a wrong one.

## The relevance pass

A check without a model can see that a file and an anchor exist. This pass asks whether the
definition still says what the code says. It covers the entries that nobody has checked for
30 days.

1. Run `concepts.py review <route>`, with `--all` for every entry. It prints `FLAGGED <term>
   (k/n runs)` with the reasons, `UNANSWERED <term>` when a run skipped an entry, and the
   entries that every run kept.
2. For each `FLAGGED` and `UNANSWERED` entry, read the file around the anchor yourself. When
   nothing is wrong, change nothing. When the wording is out of date, correct the definition,
   `Where` or `Anchor`. When the concept is gone, delete the entry: git still has it.
3. Run `concepts.py checked "<Term>" "<Term>"` for every entry that the pass covered, changed
   or not.
4. Run the repository's checks on its docs.

## The sweep for new concepts

This finds concepts that a change brought without an entry.

1. Run `concepts.py suggest <route>`. It reads the lines that were added since the date of the
   last sweep, asks for at most 8 terms, and prints a line `CANDIDATE <term>: <file> --
   <meaning>` for each. When it prints `note: input capped`, the model did not get the oldest
   lines. Read those yourself, or run it again with a narrower `added` setting, before step 3.
2. Open the file for each one, and decide. Add an entry only for a term that a reader meets
   on several pages without a definition. Skip what one page uses, and what the file itself
   explains.
3. Run `concepts.py swept`, and then the repository's checks on its docs.

## What a check can report

| Problem | Correct it like this |
| --- | --- |
| the recent page is over its limit | `concepts.py rotate`. Do not shorten entries for it |
| the anchor is in none of the `Where` files | find where the concept went (skill `git-archaeology`), and correct the entry, or delete it |
| a `Where` path does not exist | find where the file went, and correct the path, or delete the entry |
| the entries are not newest first, or not alphabetical | put them in order |
| the same term is on both pages | keep one |
| an entry lacks its dates, definition, `Where` or `Anchor` | complete it |
| the line with the date of the last sweep is missing, or in the future | write it with the real date |

_Version: 1_
_Last modified: 2026-12-27_
