# hellen

Agent skills that work in any repo, packaged as a Claude Code plugin marketplace.

A skill is a `SKILL.md` file that a coding agent loads when a task matches it.
These skills are developed in [NireBryce/nixos-configs](https://github.com/NireBryce/nixos-configs)
and were being copied by hand into other repos, with each copy reworded. hellen
holds the shared version instead, and each repo keeps only the facts it owns,
such as its branch names, command names and paths.

## Status

hellen has no plugins yet, so nothing is installable. As of 2026-12-14 it holds
this README, an `AGENTS.md` and the license. Progress is tracked in
[hellen#1](https://github.com/NireBryce/hellen/issues/1) and
[nixos-configs#722](https://github.com/NireBryce/nixos-configs/issues/722).

## Planned layout

hellen will follow the [Claude Code marketplace format](https://code.claude.com/docs/en/plugins/create-marketplace):
a `.claude-plugin/marketplace.json` that lists plugins, each holding skills
under `skills/<name>/SKILL.md`. Each plugin covers one domain, so a repo
installs only the plugins it uses.

The first plugin will be `agent-workflow`: worktrees, landing a change through
a pull request, handoffs between sessions, and filing issues. Plugins for Nix
flakes, documentation upkeep and secrets handling follow it.

## What goes in a shared skill

A shared skill gives the steps for a task and the traps of the tools involved.
Its first step tells the agent to read the repo's own conventions (`AGENTS.md`
and a rule file) for values such as the landing branch, and it still works with
generic defaults when a repo has none.

A trap that comes from how a tool works belongs in a shared skill. Flakes
ignoring untracked files is one, because it holds in every repo that uses
flakes. A fact about one repo, such as its landing branch or a host name, stays
in that repo.

Everything here is public, so each skill is checked for host names, account
names and security notes before it is added.

## License

hellen is licensed under the [Apache License 2.0](LICENSE).
