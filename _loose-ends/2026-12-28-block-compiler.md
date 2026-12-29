# Notes for building the block compiler

_Last modified: 2026-12-28_

An LLM agent wrote this note for the agent that builds
[#84](https://github.com/NireBryce/helen/issues/84), which has `helen.py` compile
`AGENTS.md` and skills from shared and local blocks. The issue has the design. This note has
what the issue leaves out: the reasons, the code to start from, and what was found in other
repositories. It waits here because two questions about the format are open.

Delete this file in the pull request that finishes the first pilot of #84. Where it disagrees
with an issue or the code, follow the issue or the code.

## Read first

- [#84](https://github.com/NireBryce/helen/issues/84) and its comment: the design, and the two
  open questions.
- [factcheck issue 196](https://github.com/NireBryce/factcheck/issues/196) and its comment: the
  same questions in full, and the specification of blocks.
- [#87](https://github.com/NireBryce/helen/issues/87): what waits for that specification.
- [#75](https://github.com/NireBryce/helen/issues/75) and its comment: the package, and
  including factcheck in it. This can come last.

## Next step

Ask the user to decide the two questions. Do not start the compiler before that. The proposals
are a nested block for one rule, and a fixed form of the note in the marker for the file to
edit.

One point about the first question is not on the issue. `scan` in factcheck wants each name
once in a file, so two shared blocks cannot both have a rule `scope`. A name that includes the
outer block, such as `write-plainly.scope`, avoids this, and is a valid name in factcheck
today. The agent that wrote this note proposed it to the user, who has not answered.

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

## Where to start in `scripts/helen.py`

- `split_template`, `chosen_settings` and `render` read `#: ` lines and fill in settings. A
  shared block can use them for a value such as the name of a branch.
- `KINDS` and `Managed` give each kind its commands and its lock file, and `Plan` works out
  what a sync changes. They write and remove whole files. A compiled file is a whole file too,
  so this fits. `remove_unlisted` deletes a file that is no longer listed, which must not
  happen to an `AGENTS.md`.
- `cmd_compare` and `check_allowed` have the key for `--seen`: the first sync over a file that
  helen did not write needs it. The first compiled `AGENTS.md` needs the same protection.
- `last_day` and `newer_own_skills` compare dates of a whole skill, and refuse when both are of
  the same day. The findings need the date of a passage, for which `git log -L` is a start.
  Nobody has tried it on moved or rewrapped text.
- `ClaudeSettings` changes a part of a file and follows a link, as `CLAUDE.md` needs.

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

- **helen's CI uses a version of factcheck without the correction for nested blocks.** The
  commit is in `.github/workflows/check.yml`. The correction is
  [factcheck pull request 198](https://github.com/NireBryce/factcheck/pull/198), and it was
  only on that repository's `experimental` on 2026-12-28. Update the commit before a test
  depends on nested blocks.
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
