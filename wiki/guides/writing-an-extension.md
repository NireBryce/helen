# Writing an extension

_Last modified: 2026-12-26_

An extension is the file `.helen/skills/extensions/<name>.md` in your repository. The first
step of the shared skill `<name>` tells the agent to read it, and to follow it where it
differs from the skill. This page says what to put into it.

## Contents

- [What goes where](#what-goes-where)
- [The form](#the-form)
- [What makes one work](#what-makes-one-work)
- [Check that it is read](#check-that-it-is-read)

## What goes where

| It is | Put it in |
| --- | --- |
| a value that a script of the skill reads | the skill's table in `config.toml`. The script does not read the extension |
| a command, path, branch, label or rule of this repository that the agent has to know | the extension |
| a mistake that was made here, with the rule that it taught | the extension, or the repository's own list of lessons |
| a trap in a tool, which holds in every repository that uses the tool | helen: [changing a shared file](changing-a-shared-file.md) |
| a rule for all work here, and not only for this skill | `AGENTS.md` or `CLAUDE.md`, which the agent reads anyway |

A value can be needed in both places. `ship` reads `base` from `config.toml`, and the
extension can say what the branch is for. Do not write the value itself twice.

## The form

There is no required form. This one is easy to scan:

```md
# ship in my-repo

The step numbers here are the skill's.

- Step 1: run `make ci`, which is what CI runs.
- Step 3: the types are `feat`, `fix` and `docs`.
- Step 4: use the sections of `.github/PULL_REQUEST_TEMPLATE.md`.
- A change to `api/` needs a line in `CHANGELOG.md`. CI fails without one.
```

- The title says which skill and which repository, because an agent can have several
  extensions open.
- Name the step that a line belongs to. The numbers of steps in shared skills stay the same.
- A line that belongs to no step stands by itself.

## What makes one work

- **Say only what differs.** A line that repeats the skill goes stale when the skill changes,
  and then the agent follows the old one.
- **Give the reason when it is not obvious.** An agent that knows why can handle a case that
  the line does not name.
- **Give the command, and not a description of it.** "Run `make ci`" and not "run the usual
  checks".
- **Point to a page, and do not copy it.** When a doc in the repository has the details, one
  line with its path is enough.
- **Say when a step does not apply here.** The agent otherwise looks for a thing that you do
  not have.

An extension that is as long as the skill is a sign that the skill does not fit. Either the
shared text assumes something that is not true everywhere, which is worth a change in helen,
or your repository needs a skill of its own, in `skills/local/`.

## Check that it is read

`check` finds an extension with the name of a skill that is not on the list. It cannot see
whether an agent follows one. To try it, start a new session and ask for the task in your own
words, without the name of the skill. Then look for something that only the extension says,
such as the form of a branch name.

See also: [the skills](../../book/src/skills.md) · [the guides](00-INDEX.md)
