# Writing an extension

_Last modified: 2026-12-31_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

An extension is a file in which you write what your repository adds to a shared skill,
or does differently. The extension of the skill `<name>` is
`.helen/skills/extensions/<name>.md`. The first step of the skill tells the agent to
read this file, and to follow it where it differs from the skill.

## Contents

- [Decide what to put in it](#decide-what-to-put-in-it)
- [Write it](#write-it)
- [Test it](#test-it)
- [Compile it into the skill](#compile-it-into-the-skill)

## Decide what to put in it

An extension is the right place for only some of your rules. This table says where to put
each kind:

| What you want to write | Where to put it |
| --- | --- |
| a value that a script of the skill reads | the skill's table in `config.toml`, because scripts do not read the extension |
| a command, a path, a branch or a rule of your repository that the agent needs for this skill | the extension |
| a mistake that was made in your repository, and the rule that prevents it | the extension |
| a problem with a tool that every repository using the tool has | [helen](changing-a-shared-file.md) |
| a rule for all work in your repository | your `AGENTS.md` or `CLAUDE.md`, which agents read for every task |

## Write it

This is an example of an extension, for the skill `ship`:

```md
# ship in my-repo

The step numbers here are the skill's.

- Step 1: run `make ci`, which is what CI runs.
- Step 3: the types are `feat`, `fix` and `docs`.
- Step 4: use the sections of `.github/PULL_REQUEST_TEMPLATE.md`.
- A change to `api/` needs a line in `CHANGELOG.md`. CI fails without one.
```

Follow these rules when you write an extension:

- Name the skill and the repository in the title, because an agent can have several
  extensions open at once.
- Say which step a line is about. helen keeps the number of a step when a skill changes.
- Leave out everything that the skill already says. If the skill changes later, a
  repeated line becomes wrong.
- Write the exact command. "Run `make ci`" is clear; "run the usual checks" is not.
- Give the reason for a rule if a reader could not guess it. An agent that knows the
  reason can decide a case that the rule does not mention.
- If your docs already explain something, link to them.
- If a step does not apply to your repository, say so. Otherwise the agent tries to do
  it.

If the extension becomes as long as the skill, the skill does not fit your repository.
Check whether the skill assumes something that is not true for every repository, and
[change helen](changing-a-shared-file.md) if it does. If the assumption is right for
other repositories, write a skill of your own in `.helen/skills/local/`.

## Test it

`check` reports an extension if its skill is not in your list. It cannot test whether
agents follow the extension. To test that:

1. Start a new session.
2. Ask for a task that the skill is for, in your own words. Do not name the skill.
3. Look for something that only the extension says, such as your format for branch
   names.

## Compile it into the skill

An agent can skip the step that tells it to read your extension. For a skill that supports it,
helen can put the extension into the skill instead. As of 2026-12-31, only helen's branch
`experimental` can do this, so set `ref` in `config.toml`, which makes helen copy all its files
from that branch. List the skill both at the top and under `[portals]`:

```toml
ref = "experimental"
skills = ["boyscouting"]

[portals]
skills = ["boyscouting"]
```

Then run `sync --update`, and `portals sync`:

```sh
python3 .helen/helen.py sync --update
python3 .helen/helen.py portals sync
```

Run `portals sync` again after each change to the extension, because `check` fails until you do.
The book says [what the compiled skill holds, and how relative links
change](../../book/src/portals.md#compile-a-skill-with-its-extension). Only some skills
[can be compiled](../internals/known-limits.md#only-some-skills-can-be-compiled).

See also: [the skills](../../book/src/skills.md) · [the guides](00-INDEX.md)
