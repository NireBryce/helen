# Writing a skill

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This chapter says what helen needs from a skill that you write, and what helen asks of a
skill before it adds it to its own catalog. You can keep a skill in your own repository,
or share it with other repositories from a fork of helen. Neither way needs anybody's
approval.

The chapter has three parts. Only the first one applies to every skill:

1. [What every skill needs](#what-every-skill-needs) is what lets an agent use it.
2. [What helen's features need](#what-helens-features-need) covers features that you can
   use or leave.
3. [helen's defaults for accepting a skill](#helens-defaults-for-accepting-a-skill) apply
   to helen's own catalog.

It does not say how to word a skill so that a model follows it well. That depends on the
model, so test your skill with the one that you use.

## What every skill needs

A skill is a folder with a file `SKILL.md`. The file starts with a name and a
description, which the agent reads to decide whether the skill fits its task:

```md
---
name: release-notes
description: Writes the release notes from the commits since the last tag.
---

# Release notes

The steps go here.
```

Give the folder the same name, in small letters, digits and hyphens. The folder can hold
scripts that the skill runs. A skill that helen copies cannot hold a symlink.

Where the folder goes depends on who uses it:

| Who uses the skill | Where its folder goes |
| --- | --- |
| one repository | `skills/local/<name>/` in its [config folder](config.md). `sync` links it into `.agents/skills/` |
| several repositories | `.agents/skills/<name>/` in a fork of helen, with a link to it from a plugin |

For a skill in a fork, make the link from the top of the fork:

```sh
ln -s ../../../.agents/skills/<name> plugins/<plugin>/skills/<name>
```

`sync` copies only the skills that a plugin links to. Commit the skill and the link, and
push them to the branch that `ref` names, which is `main` unless you set it. Then, in each
repository that uses the skill:

1. Set [`source`](config.md#configtoml) to the fork. A repository has one `source`, so all
   of its shared skills come from the fork, and so do its workflows, templates, hooks,
   rules and checks, unless their table sets another `source`.
2. Add the skill and take the newest commit:

   ```sh
   python3 .helen/helen.py add <name> --update
   ```

   `--update` is needed because `sync` otherwise stays at the commit that it took before,
   which does not have your skill.

For a repository that does not use helen yet, follow [Setting up helen](setting-up.md).
`sync` refuses a fork whose version of helen is older than the copy in the repository, so
merge helen's changes into your fork first. [Setting up helen](setting-up.md) also has the
ways to use a fork's skills without copying them, such as installing a plugin.

One name cannot be both a local skill and a shared skill of the same repository.

## What helen's features need

Each feature in this table works for a skill that has the part beside it. A skill without
the part still syncs.

| Feature | What the skill needs |
| --- | --- |
| `sync` refuses to replace your copy with an older one | the two lines under [Version and date](#version-and-date), at the end of `SKILL.md` |
| a repository adds its own facts to a shared skill | a step that tells the agent to read `.helen/skills/extensions/<name>.md`, or `.agents/.helen/skills/extensions/<name>.md`, in the repository that it changes |
| `portals sync` [puts the extension into the skill](portals.md#compile-a-skill-with-its-extension), for a skill that `[portals]` lists | that step, between the markers `<!-- block:<name>.extension -->` and `<!-- /block:<name>.extension -->` |
| a repository [replaces, drops or adds a step](portals.md#change-a-step-of-a-skill) | the steps as a numbered list, in which the number of that step occurs once in the file |

Put only the step that reads the extension between the markers, and each marker on its own
line, because `portals sync` replaces everything between them.

### Version and date

The last two lines of a `SKILL.md` give its version and the day of its last change:

```md
_Version: 1_
_Last modified: 2000-01-31_
```

The number goes up with each change. A script can write both lines:

- For a local skill, add `skill-stamps` to your [checks](checks.md), and run
  `python3 .agents/checks/skill_stamps.py update --base origin/main --folder .helen/skills/local`.
  Give your own branch in place of `origin/main`. Without `--folder`, the script does not
  look at local skills.
- In a fork, run `python3 scripts/stamp.py update --base <branch>`, with the branch that
  your work goes to. It also raises the version of helen in `scripts/helen.py`.

## helen's defaults for accepting a skill

helen uses these to decide what goes into its own catalog. A skill of your own does not
need them, and a fork can change or drop any of them. "Writing a skill" in
[`AGENTS.md`](../../AGENTS.md) has the full rules, and this is a summary.

The tests check these points of a shared skill:

- Its frontmatter has `name`, `description` and `when_to_use`, and no other key. `name` is
  the name of the folder, and `description` is at most 1024 characters.
- No value in the frontmatter starts with a quote or contains `: ` or ` #`.
- The file contains `**Form:**` and a section `## Applies to`.
- The file names the path of the extension. The markers, if it has them, are named
  `<name>.extension` and enclose that path.
- The file ends with its version and date.
- One plugin links to the skill.
- [The skills](skills.md) lists it in the table of its plugin, with its scripts and their
  settings.
- The scripts, options and skills that it names exist.
- No table in it is wrapped like text.

A reviewer checks these points:

- The skill is useful in more than one repository.
- It holds no fact about one repository, and no private name, because helen is public.
- `description` is one sentence that starts with a verb and holds no trigger conditions.
- `**Form:**` says whether the skill is a procedure, heuristics or a reference.
- The first step reads the extension. Without one, the skill uses defaults and says so.
- It does not run a command while it loads, because that runs without asking you.
- A skill that relies on guard hooks has the line `**Needs:** bash-guards`.
- Each script uses Python 3.11 or newer with only the standard library, takes the
  repository as `--repo`, and reads its settings from the table of `config.toml` with the
  name of the skill. It assumes no branch name and no folder layout.
- Each script has a test, including a case that it has to refuse.
- The pull request says how far somebody tried the skill: they read it, installed it in a
  second repository, or watched an agent follow it on a real task.

**A fork runs the same checks.** A skill that has only a name and a description syncs from
a fork, and the fork's tests and its check of versions fail on it. To accept such a skill,
change `problems` in `tests/test_skills.py`, and list the skill in `book/src/skills.md`.
Then run `python3 scripts/stamp.py update`, or remove the job `stamps` from
`.github/workflows/check.yml`.
