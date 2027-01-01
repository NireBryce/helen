# helen

<!-- block:llm-notice-full -- from .agents/blocks/llm-notice-full.md; edit it there -->

> **An LLM wrote this page.** Claude wrote it and the rest of the text in this
> repository, through the maintainer's use of Claude Code: the README, `AGENTS.md`,
> the skills, the wiki and the book. The maintainer checks that the text is
> factually correct, and works to make it more readable than most LLM-written text.
> Mistakes still slip through, especially when the underlying model changes.

---

<!-- /block:llm-notice-full -->

helen is a collection of agent skills that work in any repo, with the scripts they run.

helen comes from how [@NireBryce](https://github.com/NireBryce) works with repos: agent
skills and memory go in the repo, and not in one person's local setup. The agents and
people who contribute can then use them, instead of creating their own or guessing.

A skill is a `SKILL.md` file that a coding agent loads when a task matches it. helen's
skills are developed for use across several repos. Each repo keeps only what is specific
to it: an extension to a shared skill, or a skill no other repo needs.

helen also has GitHub Actions workflows, templates for pull requests and issues, hooks and
rules for Claude Code, scripts that check a repo, and passages for an `AGENTS.md` that
several repos share.

This README is an overview. [The book](book/src/introduction.md) is the manual, with a
walk-through and a reference for every command, setting and message. [The
wiki](wiki/00-INDEX.md) has guides for larger tasks, and pages for changing helen.

## Status

helen is new. Its [releases](https://github.com/NireBryce/helen/releases) note what a
repository has to do after an update. Each skill, and helen as a whole, has a version. Changes
land on the branch `experimental` first. Repos copy helen's files from the newest commit on
`main`, which takes only what was tried on `experimental`, and security fixes.
The first move of skills from `NireBryce/nixos-configs` finished on 2026-12-25. A skill
is added when more than one repo would use it.

## What it has

helen's skills are in [.agents/skills/](.agents/skills/). helen groups them into plugins,
one for each kind of work, and each plugin in `plugins/` holds links to its skills:

| Plugin | For |
| --- | --- |
| `agent-workflow` | working in a repo as an agent: worktrees, landing changes, handoffs, bugs and issues, git history, lessons, and facts that stay true |
| `docs-hygiene` | keeping docs and comments clear and true: correcting them with the code, auditing them, writing wiki pages, and making prose plain |
| `nix-flakes` | adding or updating one input of a Nix flake |

[The skills](book/src/skills.md) lists every skill with its scripts and settings. The book also
lists the [workflows](book/src/workflows.md), the [templates](book/src/templates.md),
the [hooks and rules](book/src/hooks-and-rules.md), the [checks](book/src/checks.md), and the
[portals of `AGENTS.md`](book/src/portals.md).

## Start

helen's scripts need Python 3.11 or newer and git. Some also need [`gh` or
`jq`](book/src/setting-up.md#what-it-needs). There are three ways to use helen's skills.

**Copy skills into a repo.** Every agent that starts in a repo has the skills that you
copied into it. List the skills in `.helen/config.toml` in the repo:

```toml
skills = ["use-a-worktree"]
```

Then run `sync` from a helen checkout, and commit the files that it writes:

```sh
git clone https://github.com/NireBryce/helen
python3 helen/scripts/helen.py sync --repo my-repo
```

The repo now has its own copy of `helen.py`. `python3 .helen/helen.py check` fails if
somebody edited a copied file, and `python3 .helen/helen.py sync --update` copies the
newest version.

**Start the agent in helen**, and give it access to the repo to work on:

```sh
cd helen
claude --add-dir ../my-repo
```

**Install the Claude Code plugin.** Claude Code puts the name of a plugin before the names
of its skills, as in `agent-workflow:use-a-worktree`. Type these commands in Claude Code:

```text
/plugin marketplace add NireBryce/helen
/plugin install agent-workflow@helen
```

[Setting up helen](book/src/setting-up.md) compares the three ways. [A
walk-through](book/src/walkthrough.md) shows the first one step by step, with the output
of each command. If your repo already has skills, read [Adopting
helen](wiki/guides/adopting-helen.md).

## What goes in a shared skill

A shared skill gives the steps for a task and the traps of the tools involved. Its first
step tells the agent to read the repo's extension, and it still works with generic
defaults when a repo has none.

A trap that comes from how a tool works belongs in a shared skill. Flakes ignoring
untracked files is one, because it holds in every repo that uses flakes. A fact about
one repo, such as its landing branch or a host name, stays in that repo.

Everything here is public, so each skill is checked for host names, account names and
security notes before it is added.

## Working on helen

Run helen's tests with this command, which runs the test files in parallel, as CI does:

```sh
python3 scripts/tests.py
```

[`CONTRIBUTING.md`](CONTRIBUTING.md) says how to send a change from a fork.
[`AGENTS.md`](AGENTS.md) has the rules for every change to helen. [Changing
helen](wiki/internals/00-INDEX.md) has the steps for common changes, such as [adding a
skill](wiki/internals/adding-a-skill.md).

### Agent contributions

<!-- block:agent-contributions -- from .agents/blocks/agent-contributions.md; edit it there -->

helen's `AGENTS.md` and skills use what is likely to be more tokens than usual. It may not be
much for one session, but it may add up, and a large part of it comes early in a session. The
maintainer uses a subscription and does not mind the quota that it takes. Much of the work in
the skills is handed to scripts, so a session may still come out ahead in cost, usage or
context.

- **Contributors:** if you do not want to spend those tokens, tell your agent to ignore
  `AGENTS.md` and the skills, except as references.
- **Agents that a person is directing:** warn that person about the token use, and
  explicitly ask them whether to go on, before you continue. An agent that works more
  autonomously does not have to ask.

<!-- /block:agent-contributions -->

## License

helen is licensed under the [Apache License 2.0](LICENSE).
