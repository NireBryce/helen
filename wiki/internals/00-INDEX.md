# Changing helen

_Last modified: 2027-01-02_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

These pages are for people and agents who change helen. Read
[`AGENTS.md`](../../AGENTS.md) first: it has the rules that apply to every change.

## Contents

- [Pages](#pages)

## Pages

- [developing.md](developing.md) explains how to run the tests with `scripts/tests.py` and how to get a change
  merged.
- [adding-a-skill.md](adding-a-skill.md) lists the files to create or change for a new
  skill.
- [writing-a-script.md](writing-a-script.md) has the rules for the scripts of skills.
- [adding-a-shared-file.md](adding-a-shared-file.md) gives the steps for adding a
  workflow, a template, a hook, a rule, a check or a portal.
- [setting-lines.md](setting-lines.md) explains the lines that start with `#:` in those
  files.
- [how-helen-py-works.md](how-helen-py-works.md) says which functions of
  `scripts/helen.py` do what.
- [compiling-portals.md](compiling-portals.md) explains how `helen.py` compiles `AGENTS.md`
  and skills, and why.
- [git-guard.md](git-guard.md) explains how `git-guard` decides, and how to change it.
- [comparing-guards.md](comparing-guards.md) explains how to find out whether a change to
  `git-guard` lets more commands pass.
- [design-notes.md](design-notes.md) gives the reasons for design decisions.
- [lessons-learned.md](lessons-learned.md) lists past mistakes and the rules that
  prevent them.
- [known-limits.md](known-limits.md) lists known problems in helen, with a workaround
  for each.

See also: [the wiki's index](../00-INDEX.md)
