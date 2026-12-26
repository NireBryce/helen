# Adopting helen

_Last modified: 2026-12-26_

This page gives an order for bringing helen into a repository that has skills, hooks or
workflows already. After each step the repository works, and each step is a commit that you
can revert by itself. For a repository that has none of these, the book's [walk-through](../../book/src/walkthrough.md) is
enough.

## Contents

- [Before you start](#before-you-start)
- [Start with an empty list](#start-with-an-empty-list)
- [Add the check to CI](#add-the-check-to-ci)
- [Move one skill](#move-one-skill)
- [Move the rest](#move-the-rest)
- [Then the other kinds](#then-the-other-kinds)
- [Tell your agents](#tell-your-agents)

## Before you start

- Commit everything. helen refuses to replace a file that the last commit does not hold.
- Find out where your skills are. Agents read `.agents/skills/`, and Claude Code reads
  `.claude/skills`. When `.claude/skills` is a real folder, helen's links are not seen there,
  and `check` fails. Move its skills into `.helen/skills/local/`, delete the folder, and let
  `sync` make the link.
- Compare your skills with [the list](../../book/src/skills.md). Only one with the same name
  can be replaced by `add`. For one that does the same under another name, delete yours in the
  same commit as you add helen's.

## Start with an empty list

Write `.helen/config.toml` with `skills = []`, and run `sync` from a helen checkout:

```sh
python3 helen/scripts/helen.py sync --repo my-repo
```

This brings in `helen.py` and the lock, and no skill. Commit it.

## Add the check to CI

Add `python3 .helen/helen.py check` to the command that runs what CI runs, or to the workflow
itself. Do this before the first skill, so that no copy is ever unchecked. To see that it
works, change a letter in `.helen/helen.py`, run the command, and expect `edited: helen.py`.

## Move one skill

Start with a skill that is used often and has no script, so that you notice soon when
something is missing.

1. Run `python3 .helen/helen.py add <skill>`. It removes your copy, and prints how to read it
   again.
2. Compare the old skill with the shared one, line by line. For each line that the shared one
   does not have, choose:

   | The line | Goes to |
   | --- | --- |
   | holds a value that a script reads, such as a branch | the skill's table in `config.toml` ([settings](../../book/src/skills.md#settings)) |
   | is true only here | the extension ([how to write one](writing-an-extension.md)) |
   | would help in any repository | helen ([how to change it](changing-a-shared-file.md)). Until it has landed, the extension |
   | says what the shared skill says in other words | nowhere |

3. Look for what names the old files, with the `git grep` that `add` printed: recipes, hooks,
   CI and docs. A doc can also cite a step of the skill by its number, and the shared skill
   can have other numbers. `step_refs.py` in helen lists those places:

   ```sh
   python3 helen/.agents/skills/move-skill-to-helen/scripts/step_refs.py --repo my-repo <skill>
   ```

4. Run your own checks, then use the skill once on a real task. Only that shows whether the
   agent reads the extension and whether the settings are right.

## Move the rest

Do one skill for each commit. A reviewer then sees one old text beside one extension. Take the
skills that send the agent to each other close together:
[Skills that work together](../../book/src/skills.md#skills-that-work-together) lists them.

A skill that only this repository needs goes to `.helen/skills/local/<name>/`, or stays where
it is in `.agents/skills/`. helen touches neither.

When another repository has the same skill and helen does not have it, it can move to helen:
[Adding a skill](../internals/adding-a-skill.md).

## Then the other kinds

Take one kind at a time: rules, templates, hooks, and workflows last. For each one:

1. Add its table to `config.toml`, with one name in the list.
2. Run `compare`, and read all of it. A line that your file has and helen's does not is either
   a behavior to keep, with a setting, or one that you decide to give up. Name what you gave
   up in the commit message.
3. Run `sync` with the key, and correct the docs that `compare` named.
4. Try it: open a pull request for a template, run a harmless command for a hook, and start a
   workflow by hand on GitHub.

A workflow can need a secret or a setting on GitHub. `sync` prints those under `left to do`,
and helen changes none of them itself.

## Tell your agents

Add a line to `AGENTS.md` or `CLAUDE.md`, because an agent that sees a mistake in a skill
corrects the file in front of it:

```md
The skills in `.helen/skills/remote/` are copies from helen, and `check` fails on an edit.
What is true only here goes in `.helen/skills/extensions/<name>.md`.
```

See also: [the guides](00-INDEX.md)
