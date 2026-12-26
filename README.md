# helen

Agent skills that work in any repo, with the scripts they run.

A skill is a `SKILL.md` file that a coding agent loads when a task matches it. helen's skills
are developed for use across several repos. Each repo keeps only what is specific to it: an
extension to a shared skill, or a skill no other repo needs.

helen does the same for GitHub Actions workflows, the templates of pull requests and issues,
and the hooks and rules of Claude Code.

This README is an overview. [The book](book/src/introduction.md) is the manual: a walk-through,
then every command, setting and message. [The wiki](wiki/00-INDEX.md) has longer guides, and
pages for changing helen.

## Status

helen is new, and has no releases: a repo takes a commit of `main`. The first move of skills
from `NireBryce/nixos-configs` finished on 2026-12-25. A skill is added when more than one repo
would use it.

## What it has

| Plugin | For |
| --- | --- |
| `agent-workflow` | working in a repo as an agent: worktrees, landing changes, handoffs, bugs and issues, git history, and facts that stay true |
| `docs-hygiene` | keeping docs and comments clear and true: correcting them with the code, auditing them, and writing wiki pages |
| `nix-flakes` | adding or updating one input of a Nix flake |

[The skills](book/src/skills.md) lists each one, with its scripts and settings. Beside them there
are [workflows](book/src/workflows.md), [templates](book/src/templates.md), and [hooks and
rules](book/src/hooks-and-rules.md).

## Start

The scripts need Python 3.11 or newer and git. Some also need [`gh` or
`jq`](book/src/setting-up.md#what-it-needs).

**Copy skills into a repo**, so that every agent that starts there has them. Write
`.helen/config.toml` in the repo:

```toml
skills = ["use-a-worktree"]
```

Then run sync from a helen checkout, and commit what it writes:

```sh
git clone https://github.com/NireBryce/helen
python3 helen/scripts/helen.py sync --repo my-repo
```

From then on the repo has its own copy of the tool. `python3 .helen/helen.py check` fails when a
copy was edited, and `sync --update` takes the newest version.

**Or start the agent in helen**, and name the repo to work on:

```sh
cd helen
claude --add-dir ../my-repo
```

**Or install the Claude Code plugin.** Skills are then named with a prefix, such as
`agent-workflow:use-a-worktree`.

```text
/plugin marketplace add NireBryce/helen
/plugin install agent-workflow@helen
```

[Setting up helen](book/src/setting-up.md) compares the three. [A
walk-through](book/src/walkthrough.md) shows the first with the output of each command. For a repo
that has skills of its own, read [Adopting helen](wiki/guides/adopting-helen.md).

## What goes in a shared skill

A shared skill gives the steps for a task and the traps of the tools involved. Its first step
tells the agent to read the repo's extension, and it still works with generic defaults when a repo
has none.

A trap that comes from how a tool works belongs in a shared skill. Flakes ignoring untracked files
is one, because it holds in every repo that uses flakes. A fact about one repo, such as its landing
branch or a host name, stays in that repo.

Everything here is public, so each skill is checked for host names, account names and security
notes before it is added.

## Working on helen

```sh
python3 -m unittest discover -t . -s tests
```

[`AGENTS.md`](AGENTS.md) has the rules for each change, and [Inside
helen](wiki/internals/00-INDEX.md) the steps for the common ones, such as [adding a
skill](wiki/internals/adding-a-skill.md).

## License

helen is licensed under the [Apache License 2.0](LICENSE).
