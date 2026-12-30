# Compiling portals

_Last modified: 2026-12-29_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page explains the part of `scripts/helen.py` that compiles `AGENTS.md` from shared and
local portals. The book's chapter on [portals](../../book/src/portals.md) describes what the
commands do.

## Contents

- [The code](#the-code)
- [The reasons](#the-reasons)

## The code

`portals` writes one file from many, so it does not use `Plan`:

- `portals_in` reads the markers in a Markdown file, by the [text portal
  specification](https://github.com/NireBryce/text-portal/blob/main/SPEC.md). `PORTALS` is the
  version that it follows. `tests/test_text_portal.py` runs the cases of the specification.
- A `Portals` object has the shared and the local texts. `check_names` refuses a name that leads
  to nothing, and `compiled` returns the text of `AGENTS.md`.
- `PortalPlan` is the counterpart of `Plan`. Its method `adopt` takes the marked text out of an
  `AGENTS.md` that helen did not write, and `choose` compares the days of two texts.
- `passage_day` asks `git blame` when some lines changed.
- `compiled_skill` puts an extension into a skill, in place of the step that reads it.
  `moved_text` corrects the headings and the relative links.
- `judged` decides which findings are open, and `finding` prints one.
- `ManagedPortals` extends `Managed`. It names the portal that somebody edited, and compares the
  local portals with the lock file.

`cmd_portals_decide` compiles from `portals/shared/` in the config folder, so it needs no network.

## The reasons

An agent is less likely to read a second file that adds to `AGENTS.md`, so helen compiles the
shared text and the text of the repository into one
([issue 84](https://github.com/NireBryce/helen/issues/84)).

- **The markers are those of factcheck**, which are now the text portal specification. With
  markers of helen's own, a passage that factcheck compares would need two pairs. Their keyword
  is `block`, although everything else is called a portal (the user, 2026-12-29).
- **A local file with the name of a rule replaces that rule.** The library of the specification
  finds the text of a portal by the name of its file in the same way. A change is about a whole
  rule, because a change to single lines stops fitting when helen changes the wording.
- **A compiled skill is in a folder of its own.** `skills/remote/` has exact copies, which `check`
  compares with helen, so `portals sync` writes to `skills/compiled/` and changes the link. The
  extension stays in its file, because an agent that works from another repository reads it there.
- **helen's own `AGENTS.md` has `source = "here"`.** The lock file of another repository names the
  commit of helen that its portals came from. In helen, that would be the commit that is being
  written. The lock file has a hash of each shared portal in place of the commit.
- **The compiled file has no markers around unchanged rules.** Agents read it in each session,
  and two comments for each rule would make it much longer.
- **`sync` writes the text that it keeps to a local portal at once**, also while the finding is
  open. The compiled file then depends only on files that git tracks, and `portals decide` needs
  no network.

See also: [how `helen.py` works](how-helen-py-works.md) · [design notes](design-notes.md) ·
[changing helen](00-INDEX.md)
