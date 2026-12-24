# hellen

Agent skills that work in any repo, with the scripts they run.

A skill is a `SKILL.md` file that a coding agent loads when a task matches it.
hellen's skills are developed for use across several repos. Each repo keeps
only what is specific to it: an extension to a shared skill, or a skill no
other repo needs.

## Status

hellen is new. As of 2026-12-24 it has one plugin, `agent-workflow`, with one
skill, `use-a-worktree`. Progress is tracked in
[hellen#1](https://github.com/NireBryce/hellen/issues/1) and
[nixos-configs#722](https://github.com/NireBryce/nixos-configs/issues/722).

The scripts need Python 3.11 or newer and git, and nothing else.

## Three ways to use the skills

**Start the agent in hellen.** Clone it, start the agent there, and name the
repo to work on. Every shared skill is available, and each one reads the
extension kept in the repo it is changing.

```sh
git clone https://github.com/NireBryce/hellen
cd hellen
claude --add-dir ../my-repo
```

**Copy skills into a repo.** Use this when the agent starts in the repo itself,
as in a cloud session or an editor. Write `.hellen/config.toml` in the repo:

```toml
skills = ["use-a-worktree"]
```

Then run sync from a hellen checkout, and commit what it writes:

```console
$ python3 scripts/hellen.py sync --repo ../my-repo
linked .agents/skills/use-a-worktree
linked .claude/skills
synced 1 skill(s) from hellen f9427d4c1b2a
```

**Install the Claude Code plugin.** Skills are then named with a prefix, such
as `agent-workflow:use-a-worktree`.

```text
/plugin marketplace add NireBryce/hellen
/plugin install agent-workflow@hellen
```

An agent in a repo with none of these can clone hellen into a scratch
directory, run `python3 scripts/hellen.py list` there for the path of each
`SKILL.md`, and read the one it needs.

## The config folder in a repo

The folder is `.hellen/` or `.agents/.hellen/`, whichever the repo prefers. A
repo that has both gets an error.

| Path in the folder | Written by | Holds |
| --- | --- | --- |
| `config.toml` | you | which shared skills to copy, and settings their scripts read |
| `skills/extensions/<name>.md` | you | what this repo adds to the shared skill `<name>` |
| `skills/local/<name>/` | you | a skill only this repo has |
| `skills/remote/<name>/` | sync | an exact copy of a shared skill |
| `lock.json` | sync | the hellen commit the copies came from, and their hashes |
| `hellen.py` | sync | a copy of the tool, so the repo can check itself |

`sync` links the remote and local skills into `.agents/skills/`. Extensions and
settings are read from the repo being changed, so they also work when the agent
starts in hellen and nothing has been copied.

This `config.toml` tells `use-a-worktree` where branches start:

```toml
skills = ["use-a-worktree"]

[use-a-worktree]
base = "origin/develop"
protected = ["release"]
```

To check the copies, for example in CI:

```console
$ python3 .hellen/hellen.py check
ok: 1 shared, 0 local
```

`check` fails when a copy was edited, a link is missing, or an extension names
a skill the repo does not list.

To move to hellen's newest commit, run `python3 .hellen/hellen.py sync
--update`. To try an edit before it lands in hellen, run sync with `--from
<your hellen checkout>`; `check` fails until the edit is committed there and
synced again.

## What goes in a shared skill

A shared skill gives the steps for a task and the traps of the tools involved.
Its first step tells the agent to read the repo's extension for values such as
the landing branch, and it still works with generic defaults when a repo has
none.

A trap that comes from how a tool works belongs in a shared skill. Flakes
ignoring untracked files is one, because it holds in every repo that uses
flakes. A fact about one repo, such as its landing branch or a host name, stays
in that repo.

A step the skill repeats the same way every time is a script in the skill's
`scripts/` folder.

Everything here is public, so each skill is checked for host names, account
names and security notes before it is added.

## Working on hellen

```sh
python3 -m unittest discover -t . -s tests
```

`AGENTS.md` has the rules for adding a skill.

## License

hellen is licensed under the [Apache License 2.0](LICENSE).
