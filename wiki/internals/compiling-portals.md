# Compiling portals

_Last modified: 2026-12-31_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page explains the part of `scripts/helen.py` that compiles `AGENTS.md` from shared and
local portals, and a skill with the extension of a repository. The book's chapter on
[portals](../../book/src/portals.md) describes what the commands do.

## Quick facts

- The code is in `scripts/helen.py`. `Portals` merges the texts, and `PortalPlan` plans a sync.
- A rule is `<portal>.<rule>`, and a changed step of a skill is `<skill>.step-<number>`.
- `merged` decides what needs no finding, and `judged` which findings are open.
- After you change the merge, add the new case to `tests/test_portals_merge.py`.

## Contents

- [Quick facts](#quick-facts)
- [The code](#the-code)
- [Compiling a skill](#compiling-a-skill)
- [The generated tests of the merge](#the-generated-tests-of-the-merge)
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

## Compiling a skill

A compiled skill is a copy of a shared skill that has the extension of one repository in it,
because an agent can skip the step that tells it to read the extension.
[The book](../../book/src/portals.md#compile-a-skill-with-its-extension) says how a repository
asks for one.

A skill can be compiled when it marks that step with the portal `<name>.extension`, as "Writing
a skill" in [`AGENTS.md`](../../AGENTS.md) describes. `compiled_skill` makes these changes to the
text of `SKILL.md`:

- It adds a comment under the frontmatter that names the source and the file to edit.
- It replaces the marked step with `SKILL_STEP`. An agent that changes this repository follows
  the text at the end of the skill. An agent that changes another repository ignores that text,
  and reads the extension there.
- It puts the extension at the end, before the lines with the version and the date, as the
  portal `<name>.here`. `moved_text` leaves out the title of the extension, puts each heading
  one level lower, and rewrites relative links.

`compiled_skill` refuses a skill without the marked step, a repository without an extension for
the skill, and an extension that would take the end of the skill into a block of code or a
marker. `ManagedPortals.skill_files` also copies the other files of the skill, such as its
scripts. `portals sync` does not write into a folder of `skills/compiled/` that is a link.

`portals` also changes numbered steps. `numbered_steps` finds the items of numbered lists, so
a skill needs no markers for this. A changed step has the name `<skill>.step-<number>` and is
in `Portals.overrides`, so bases, findings, `decide` and carrying work as for a rule. Its texts
are in `portals/skill-steps/`, and not in `portals/local/`, because no list in `AGENTS.md` has
them.

A number alone does not say which step a change is for, because helen can insert or remove
steps. The lock file keeps a hash and the title of every step of a changed skill. `moves_of`
compares them with helen's skill, by text and then by title, and the decisions of the lock
file follow each step. helen never infers which step a number in the repository's files means:
`moved_since` lists each
number or name that now means another text, and `sync` refuses until `--renamed` confirms
them.

A step goes on through its indented lines, and through a block of code that is indented under
it. So a skill of helen's has to indent such a block, and `tests/test_skills.py` fails
otherwise. One case is allowed: a block that belongs to the whole list is not indented, and has
a sentence before it.

## The generated tests of the merge

`tests/test_portals_merge.py` builds rules from a list of words, changes helen's copy and the
repository's copy in each pair of ways that its table `EXPECTED` lists, and compares what
`merged` and `judged` do with the table. `git merge-file` is a second opinion on the carried case. An example that a person writes shows only the case that
the person thought of (§24 in [lessons learned](lessons-learned.md)). After you change the merge,
add the new kind of change to `HELENS` or `HERES`, with its rows in `EXPECTED`.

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
- **helen keeps the base of each replaced rule.** Days tell which of two texts is newer, and not
  which one somebody changed. `git blame` stays for the first adoption, where there is no base
  (2026-12-31).
- **A repository's own paragraph is carried.** helen attaches it before or after its new text,
  and never splices inside its own text. So this is not the dropped idea of changes to single
  lines, which would let a repository edit helen's lines. The plan of the portals model proposed
  it (2026-12-31).
- **The compiled file has no markers around unchanged rules.** Agents read it in each session,
  and two comments for each rule would make it much longer.
- **`sync` writes the text that it keeps to a local portal at once**, also while the finding is
  open. The compiled file then depends only on files that git tracks, and `portals decide` needs
  no network.

See also: [how `helen.py` works](how-helen-py-works.md) · [design notes](design-notes.md) ·
[changing helen](00-INDEX.md)
