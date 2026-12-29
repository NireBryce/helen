# Language examples

_Last modified: 2026-12-28_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page has pairs of passages. The first of each pair is what an agent wrote, and the
second is the same passage in plain prose. Read it when a problem in the table of the
skill [`plain-prose`](../../plugins/docs-hygiene/skills/plain-prose/SKILL.md) is not
clear. The passages are from the docs, issues and pull requests of helen, factcheck and
nixos-configs.

Add a pair when a person rewrites an agent's text and the problem is not on this page.
Copy both passages without changes, and say in one line what changed.

## Contents

- [Quick facts](#quick-facts)
- [A sentence the reader has to decode](#a-sentence-the-reader-has-to-decode)
- [A pronoun whose referent is out of sight](#a-pronoun-whose-referent-is-out-of-sight)
- [A saying in place of an instruction](#a-saying-in-place-of-an-instruction)
- [A contrast that adds nothing](#a-contrast-that-adds-nothing)
- [A sentence that needs its heading](#a-sentence-that-needs-its-heading)
- [A term used before it is explained](#a-term-used-before-it-is-explained)
- [A section that only gives provenance](#a-section-that-only-gives-provenance)
- [A narrated sequence](#a-narrated-sequence)
- [A sentence that explains why the evidence matters](#a-sentence-that-explains-why-the-evidence-matters)
- [A reason that describes the feature](#a-reason-that-describes-the-feature)
- [A table cell that finishes its column header](#a-table-cell-that-finishes-its-column-header)
- [A problem stated as if the tool still has it](#a-problem-stated-as-if-the-tool-still-has-it)

## Quick facts

- Say directly what happens and why.
- Repeat the noun when "it", "neither" or "the others" refers to an earlier sentence.
- Write the instruction, not a saying that implies it.
- Drop "and not Y" when "X" already says everything.
- Write each sentence so that it makes sense without its heading, and each table cell so
  that it makes sense without the header of its column.
- Explain a term before you use it, in headings too.
- Give the origin of a fact in one line with a date.
- Give steps that a reader can repeat, not the story of one session.
- State the consequence, and leave out "that matters because".
- Under "Why", say what was wrong before the change.
- If a tool reports a problem, do not write that nothing reports it.

## A sentence the reader has to decode

This passage is from helen's manual, in the chapter about sharing hooks. The reader has to
work out that the hook gives no sign of the problem, and that `check`
therefore reports it.

Before:

```
a hook
that nothing runs looks the same as one that has nothing to say. Take the entry out, and it
is reported:
```

After:

```
`check` also reports a hook that has no entry in the settings, because Claude Code gives
no error for it. To see this, save the old settings again as `.claude/settings.json`:
```

The rewrite names the command, the condition and the reason.

## A pronoun whose referent is out of sight

This passage is from the guide to adopting helen, in helen's wiki. "Neither" refers to two
folders in the sentence before it, and "touches" does not say what helen
leaves alone.

Before:

```
A skill that only this repository needs goes to `.helen/skills/local/<name>/`, or stays where
it is in `.agents/skills/`. helen touches neither.
```

After:

```
Keep a skill that only your repository needs. You can leave it in `.agents/skills/` or
move it to `.helen/skills/local/<name>/`. helen does not change skills in either place.
```

The rewrite says what does not change, and that it is the skills in both
places.

## A saying in place of an instruction

This passage is from helen's wiki, in a list of rules for scripts. The second sentence is
true, but does not say what to do.

Before:

```
- Delete only what the script made itself, or what it can prove has landed. The name of a branch
  proves nothing.
```

After:

```
- Delete a branch or a worktree only if the script created it, or if its commits are in
  the base branch. Do not decide from its name whether a branch was merged.
```

The rewrite gives the instruction, and says what counts as proof.

## A contrast that adds nothing

This passage is from the guide to writing an extension, in helen's wiki. The habit is "X,
and not Y", where X alone is the whole rule.

Before:

```
- **Give the command, and not a description of it.** "Run `make ci`" and not "run the usual
  checks".
```

After:

```
- Write the exact command. "Run `make ci`" is clear; "run the usual checks" is not.
```

The rewrite states the rule once, and shows a good and a bad example.

## A sentence that needs its heading

This passage is from helen's manual, under the heading "Network". A reader who skims past
the heading does not know what "none" is.

Before:

```
`check` and `list` use none.
```

After:

```
`list` and `check` do not use the network.
```

The rewrite names the network in the sentence.

## A term used before it is explained

This heading is from the guide to adopting helen, in helen's wiki. "Kind" is a
word from helen's code that the page never explains.

Before:

```
## Then the other kinds
```

After:

```
## Add rules, templates, hooks and workflows
```

The rewrite names the four types of file.

## A section that only gives provenance

Before, a section of an issue body:

```
## Where it came from

The skills work on 2026-12-15, where the command was moved to pass
`skill-files`.
```

After, one line under the issue's Problem section:

```
Moved out of the fence on 2026-12-15 to pass `skill-files`.
```

The section heading and the sentence without a verb are gone; the fact
is one dated line.

## A narrated sequence

Before:

```
To clear it, the agent had to check by hand that no git process was
running, read the lock's mtime, delete it, run the export again (it
committed but the push was rejected because the remote had moved), and
run it a third time to pull, rebase and push.
```

After:

```
Clearing it took three steps: confirm no git process is running
(`pgrep -a git`), delete the lock, run the export twice (the first push
was rejected because the remote had moved).
```

The steps are a list a reader can repeat, with the command, rather than
the story of one session.

## A sentence that explains why the evidence matters

Before:

```
That matters because a session that reads agent-written text as the
user's decision treats an earlier session's guess as settled.
```

After, with the consequence stated directly:

```
A session that reads an agent's text as the user's decision treats an
earlier guess as settled.
```

"That matters because" adds nothing the consequence does not already
say.

## A reason that describes the feature

This passage is from the "Why" section of a factcheck pull request. The first version
describes the feature, and does not say which problem it solves.

Before:

```
A mirror links two places. A library lets one passage appear in any
number of files, with one file to edit.
```

After:

```
A passage repeated in three or more files needs one mirror per copy,
each pointing at whichever file holds the original. With a library, the
passage lives in a file of its own, and every copy is checked against
that file.
```

## A table cell that finishes its column header

This passage is from the table of checks in factcheck's README, where the column was headed
"claims it checks". Each cell only made sense read as the end of that
header, and a reader scanning the rows met a fragment such as the one
below. The user pointed this out. The column is now headed "what it
checks", and each cell opens with a full sentence.

Before:

```
| `conflicts` | a merge left its conflict markers in a doc: a
`<<<<<<<` or `>>>>>>>` line, ... Hard in prose, REVIEW inside fenced
code; ...
```

After:

```
| `conflicts` | Reports conflict markers that a merge left in a doc:
a `<<<<<<<` or `>>>>>>>` line, ... A finding in prose is hard, and one
inside fenced code is a REVIEW. ...
```

## A problem stated as if the tool still has it

This passage is from factcheck's README. factcheck is a program that reports outdated
docs. A reader can take "nothing flags" to include factcheck, and conclude that it does not
work.

Before:

```
Renaming or deleting a file, or changing a config value, does not
update the prose that mentions it, and nothing flags the stale text.
factcheck finds those mentions.
```

After:

```
When someone renames or deletes a file, or changes a config value, git
does not check the prose that mentions it. Without factcheck, a stale
mention stays until a reader notices it. factcheck finds those mentions.
```

The rewrite names git as the program that does not check, and limits the problem to
"without factcheck".
