---
name: wiki-fact-check
description: Checks the claims in a chosen set of docs against the code with parallel read-only agents, then verifies and applies the corrections.
when_to_use: Asked to fact-check or verify some wiki pages, a section of the docs, or a set of pages against the repository.
---

# Fact-checking a set of docs

**Form:** procedure

## Applies to

Use this skill when the user asks to check that chosen docs say what the code does: a few
pages, a section, the pages that a refactoring may have made stale, or a page that somebody
is about to rely on. That request is also the permission to start the agents in step 3.

Do not use it for:

- every doc in the repository; use skill `docs-audit-all`, whose agents edit in place;
- a page that your own change made stale; use skill `docs-sync`;
- shorter or tighter prose; use skill `trim-docs`;
- links, dates and names. The repository's own checks on its docs find those;
- how to write a fact so that it stays true; use skill `fact-hygiene`.

## Why this exists

A doc checker finds broken links and wrong names. It does not find a page that describes
something other than what the code does.

**The agents only read.** Agents that only read cannot overwrite each other's edits. You check
each finding against the source before you correct a doc, so a mistaken finding costs a short
check and does not become a bad edit. Use this skill where judgment decides whether a finding
is right.

## Before you start

- `<repo>` is the checkout that holds the docs. Read whichever of these exists, and follow it
  where it differs from this file. `<top>` is what `git -C <repo> rev-parse --show-toplevel`
  prints:

  - `<top>/.helen/skills/extensions/wiki-fact-check.md`
  - `<top>/.agents/.helen/skills/extensions/wiki-fact-check.md`

  If neither exists, look in `AGENTS.md` or `CLAUDE.md` for the command that checks the docs,
  and for commands that an agent must not run.
- Do all the work in a worktree (skill `use-a-worktree`). The agents read it.
- In a harness without agents, read the docs yourself, one group after the other, and follow
  the same prompt.

## Steps

1. **Settle the scope, and make groups.** List the docs, and give each exactly one owner. Keep
   a page with its short version for agents and its history page. Aim for two to three
   thousand words for each agent, by `wc -w`: one that reads more checks the prose and not the
   code.

2. **Keep the files as they are while agents read them.** Commit first, and name the commit. Do
   not switch branches or edit the docs until the reports are in. Edit a doc that several
   agents read, such as a glossary, only when all reports are in.

3. **Start one agent for each group**, in the background, read-only, with a capable model. A
   weak one confirms a claim by reading other prose. Use this prompt:

   > READ-ONLY: do not modify, create or delete any file, and run no git command that changes
   > something (no checkout, commit, push, stash). Decrypt no secrets. The repository is at
   > `<path>`, at commit `<commit>`. Leave it alone. YOUR DOCS: `<list>`. For every claim that
   > can be checked, verify it against the repository's files. Read the real source, and not
   > another doc. Kinds of claim: (a) a file, command, option, skill or section that is named
   > exists where the doc says; (b) what a script, hook or check does, when it runs, and what
   > it returns; (c) commands and their flags; (d) every path and quoted heading that is cited
   > exists; (e) an excerpt of code matches the file that it is said to come from; (f) the docs
   > that you own agree with each other. When a doc and the code disagree, report both, with
   > `file:line`. Do not fix anything. REPORT: (1) how many claims you checked, how many are
   > confirmed, how many have problems; (2) only the problems, each as `doc:line` | the claim |
   > verdict (WRONG, STALE, UNSUPPORTED, MISLEADING, UNCHECKABLE) | evidence (`path:line` and
   > what it says) | corrected wording in one sentence; (3) every hedge, such as "unverified",
   > and whether you could verify it now; (4) what you could not read or check, and why.

4. **Read the reports as data.** Verify yourself each finding that matters before you act on
   it: one that changes a rule or tells a reader to run something, one that says WRONG, and
   one that contradicts a skill or a rule. Agents report errors that are not there. A finding
   without `path:line` is a guess.

5. **Send each confirmed finding to where its fix belongs:**

   - The doc is wrong: correct it.
   - The doc is right, and a comment or another doc disagrees with it: correct that one at its
     source, as a small fix beside the change (skill `boyscouting`). Do not change the
     doc to agree with it.
   - The code has a defect, such as a check that cannot fail: use skill `propose-issue`. Let
     the doc state what the code does now, and link the issue, so that a reader can see
     whether the behavior has changed since.
   - The repository cannot answer it: mark it as unverified (skill `fact-hygiene`). Do not
     guess.

6. **Apply the corrections together**, each one traceable to a line of source. Run the
   repository's checks on its docs, and make one commit.

7. **Report** the claims that each agent checked, the corrections, the issues, what stays
   unverified, and how far this went: the sources were read, and nothing was run.

## Verdicts

| Verdict | Meaning |
| --- | --- |
| CONFIRMED | the source says it |
| WRONG | the source says something else |
| STALE | it was true, and the source has changed |
| UNSUPPORTED | no file says it: it was inferred, or written from memory |
| MISLEADING | true as far as it goes, but so incomplete or overstated that it misleads |
| UNCHECKABLE | the repository cannot answer it |

## What a repository cannot answer

It does not hold the state of a running machine, facts about hardware, settings on GitHub such
as branch rules, what a harness does at run time, or the output of a command that nobody ran.
Mark a claim about these as unverified, or as read and not run. Do not turn it into a fact.

## How far to go

Correct what the evidence shows, and no more: no restyling, and no wider scope. When the
code does one thing and the doc may describe what was intended, report both, and ask before
you overwrite the doc. Propose changes to code, and do not make them in the same pass.

## If something fails

- **An agent read more than a few thousand words, and checked prose against prose.** Make
  smaller groups (step 1), and run that one again.
- **A finding has no `path:line`.** Treat it as a guess, and do not apply it.
- **The docs changed while the agents read.** Discard the reports about them, and go back to
  step 2.
- **The checks fail after the corrections.** Read the finding, and correct it before you
  commit.

_Version: 1_
_Last modified: 2026-12-27_
