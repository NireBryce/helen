# hellen

Generic agent skills, shared across repos.

Skills (`SKILL.md` files that a coding agent loads on demand) are developed in
[NireBryce/nixos-configs](https://github.com/NireBryce/nixos-configs) and used
in other repos. Copying them by hand and rewording each copy duplicates the
work, and the copies drift. `hellen` is the shared home: the generic part of
each skill lives here, and each repo keeps only the facts it owns.

## Status

Early. As of 2026-12-14 this repo holds only a license and this README. No
plugin exists yet, so there is nothing to install. The work is tracked in
[#1](https://github.com/NireBryce/hellen/issues/1) and
[nixos-configs#722](https://github.com/NireBryce/nixos-configs/issues/722).

## How it will work

`hellen` is to be a [Claude Code plugin marketplace](https://code.claude.com/docs/en/plugins/create-marketplace):
a repo with a `.claude-plugin/marketplace.json` that lists plugins, each of
which carries skills under `skills/<name>/SKILL.md`. Once the first plugin
exists, installing it will look like:

```text
/plugin marketplace add NireBryce/hellen
/plugin install <plugin>@hellen
```

`SKILL.md` is a plain markdown format, so an agent in another harness can read
the same files by copying or linking them.

### Plugins, split by domain

A repo installs only the plugins it uses. Planned, not final:

| Plugin | Covers |
| --- | --- |
| `agent-workflow` | worktrees, landing changes through a PR, handoffs, filing issues, reviews |
| `nix-flakes` | adding flake inputs and modules, Home Manager dotfiles, packages, and the traps of working with flakes |
| `docs-hygiene` | keeping wiki and docs in step with code, fact-checking, trimming |
| `secrets-sops` | keeping secret values out of a conversation, sops-managed files |

### Shared layer and repo layer

A shared skill holds the mechanism and the order of steps. Its first step is to
read the repo's own conventions (`AGENTS.md` and a rule file), which supply the
values: branch names, command names, paths. A skill must still work, with
generic defaults, when a repo has no such layer.

A line belongs here if it stays true and useful in a repo that has never seen
the one it came from. A trap that comes from how a tool works, such as flakes
ignoring untracked files, belongs here as a plain statement. A fact about one
repo, such as its landing branch or a host name, stays in that repo.

Everything in this repo is public. A skill is checked for host names, account
names and security notes before it is added.

## License

[Apache License 2.0](LICENSE).
