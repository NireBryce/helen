# Compiling blocks

_Last modified: 2026-12-29_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page explains the part of `scripts/helen.py` that compiles `AGENTS.md` from shared and
local blocks. The book's chapter on [blocks](../../book/src/blocks.md) describes what the
commands do.

## Contents

- [The code](#the-code)
- [The reasons](#the-reasons)

## The code

`blocks` writes one file from many, so it does not use `Plan`:

- `portals_in` reads the markers in a Markdown file, by the [text portal
  specification](https://github.com/NireBryce/text-portals/blob/main/SPEC.md). `PORTALS` is the
  version that it follows. `tests/test_text_portals.py` runs the cases of the specification.
- A `Blocks` object has the shared and the local texts. `check_names` refuses a name that leads
  to nothing, and `compiled` returns the text of `AGENTS.md`.
- `BlockPlan` is the counterpart of `Plan`. Its method `adopt` takes the marked text out of an
  `AGENTS.md` that helen did not write, and `choose` compares the days of two texts.
- `passage_day` asks `git blame` when some lines changed.
- `judged` decides which findings are open, and `finding` prints one.
- `ManagedBlocks` extends `Managed`. It names the block that somebody edited, and compares the
  local blocks with the lock file.

`cmd_blocks_decide` compiles from `blocks/shared/` in the config folder, so it needs no network.

## The reasons

An agent is less likely to read a second file that adds to `AGENTS.md`, so helen compiles the
shared text and the text of the repository into one
([issue 84](https://github.com/NireBryce/helen/issues/84)).

- **The markers are those of factcheck**, which are now the text portal specification. With
  markers of helen's own, a passage that factcheck compares would need two pairs.
- **A local file with the name of a rule replaces that rule.** The library of the specification
  finds the text of a block by the name of its file in the same way. A change is about a whole
  rule, because a change to single lines stops fitting when helen changes the wording.
- **The compiled file has no markers around unchanged rules.** Agents read it in each session,
  and two comments for each rule would make it much longer.
- **`sync` writes the text that it keeps to a local block at once**, also while the finding is
  open. The compiled file then depends only on files that git tracks, and `blocks decide` needs
  no network.

See also: [how `helen.py` works](how-helen-py-works.md) · [design notes](design-notes.md) ·
[changing helen](00-INDEX.md)
