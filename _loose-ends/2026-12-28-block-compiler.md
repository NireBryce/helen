# Notes for building the block compiler

_Last modified: 2026-12-29_

An LLM agent wrote this note for the agent that builds
[#84](https://github.com/NireBryce/helen/issues/84), which has `helen.py` compile
`AGENTS.md` and skills from shared and local blocks. The issue has the design. This note has
what the issue leaves out: the reasons, and what was found in other repositories. The compiler
for `AGENTS.md` exists since 2026-12-29 (`helen.py blocks`). The pilots have not started.

Delete this file in the pull request that finishes the first pilot of #84. Where it disagrees
with an issue or the code, follow the issue or the code.

## Read first

- [#84](https://github.com/NireBryce/helen/issues/84): the design.
- [The text portal specification](https://github.com/NireBryce/text-portals/blob/main/SPEC.md),
  version 1. It answers the two questions that the comment on #84 asks: a rule is a nested block
  named `<block>.<rule>`, and a marker names the file to edit as `source="<path>"`.
- [The chapter about blocks](../book/src/blocks.md), and
  [compiling-blocks.md](../wiki/internals/compiling-blocks.md) about the code.
- [#75](https://github.com/NireBryce/helen/issues/75) and its comment: the package, and
  including factcheck in it. This can come last.

## Next step

Do the pilot with "Writing plainly" in helen and in one other repository, with the skill
[`sort-blocks`](../plugins/agent-workflow/skills/sort-blocks/SKILL.md). Two things are open:

- **helen cannot compile its own `AGENTS.md` yet.** The lock file names the commit that the
  blocks came from, and in helen that is the commit that is being written. Until then,
  `tests/test_blocks.py` compares the rules of `AGENTS.md` with `blocks/write-plainly.md`.
- **Skills are not compiled.** Step 3 of #84 needs it: `sync` has to write a compiled skill to
  another folder than `skills/remote/`, and to change the link in `.agents/skills/`.

## What the user decided, and why

- **Compile into one file.** Agents are less likely to read an extension of `AGENTS.md` that is
  a separate file.
- **Script as much as possible.** An agent does only what needs judgment.
- **factcheck is optional for syncing.** Copying a skill unchanged keeps working, but is no
  longer the main way.
- **A finding in place of a rule about which repository wins.** When the dates do not settle a
  difference, or the text of the repository is newer, helen prints a finding that a person and
  an agent can both use. The user left open whether this needs a skill or an entry in
  `AGENTS.md`. The issue proposes the skill `sort-blocks`, which each finding names.
- **"Block" can stay the name.** The user considered another name because it is easier to say,
  and sees no practical difference while the format is the same.

## Ideas that were dropped

- **Markers of helen's own**, such as `<!-- helen:<name> -->`. In `nixos-configs`, one block
  would then need two pairs of markers, because factcheck compares the same text.
- **Changes to single lines of a shared text.** They stop fitting each time helen changes the
  wording. A change is about a whole rule.
- **Moving the sections of an existing `AGENTS.md`.** Its position matters little to an agent
  that reads the whole file, and other files cite the headings.
- **factcheck as a dependency or a flake input of helen.** Either one leaves out some way to
  install helen. The comment on #75 has the copy that replaces both ideas.
- **Plugins of factcheck that call it as a command.** factcheck loads them and calls their
  functions. helen itself runs factcheck only as a command.

## What is in the other repositories

As of 2026-12-28:

- **`nixos-configs`** has most of the work. Its `AGENTS.md` has a block `write-plainly`, and
  `[[mirrors]]` in its `factcheck.toml` copies the block to `writing-style-guide.md`. It has no
  `[blocks]` table. A pilot there has to keep that copy correct.
- **Its version of "Writing plainly"** has rules that helen lacks: the shape of issues and pull
  requests, a page of examples, and a small model for reading long output. It lacks some that
  helen has: write the instruction itself, name who acts, absolute dates, and "likely" for a
  cause. It has the rules for names of variables, severity and copied values in other sections,
  so a local change would drop those three from the shared block. This is from reading both
  files. Nobody compared the dates of the passages.
- **Its section "Conventions"** says that helen's text comes last when dates do not settle a
  difference. helen's "When two repos differ" says to ask the user. Both have to change when the
  findings work.
- **Short extensions for the pilot with a skill:** `boyscouting` and `boyscouting-all`, in its
  `.helen/skills/extensions/`.
- **`factcheck` and `polymorph`** share almost no exact lines with helen's `AGENTS.md`, so a
  person or an agent has to match the rules.

## Traps

- **An older checkout of factcheck can refuse helen's settings**, because it does not know the
  plugin `lesson-refs`. Run the commit that CI uses.
- **Some files in `hooks/` are not valid Python until `hooks sync` has filled in settings**
  such as `@message-commands@`. Test the copy that sync writes.
- **Two scripts that share a function each have a copy.** List it in `SHARED` in
  `tests/test_copies.py`, which also reads the hooks since #86.

## Also open

- **The hooks of [#86](https://github.com/NireBryce/helen/pull/86) have not run in a real
  session.** `git-guard` stops a `git remote set-url` without a full path, and `remote-path`
  asks for the path when a reply shows such a command. Other repositories get them after a
  promotion to `main` and a sync, and have to list `remote-path`. helen's own checkout runs no
  hooks, and nobody has decided whether it should.
- **Seven plugins in `nixos-configs` import parts of factcheck that are not public**:
  `genregions`, `config`, `gitfiles` and three modules in `checks`. factcheck's
  `book/src/plugin-api.md` lists the public ones. No issue exists for this.
