# How it works

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

helen is a git repository with files to share and one script, `scripts/helen.py`. The
script copies the files you choose into your repository, and later checks that nobody
edited the copies. It runs only when you call it.

## Shared files and your own files

This diagram shows the files that `helen.py` copies into your repository, and the files
that you write yourself:

```text
helen                                    your repository
-----                                    ---------------
.agents/skills/<name>/           ----->  .helen/skills/remote/<name>/         an exact copy
                                         .helen/skills/extensions/<name>.md   yours
                                         .helen/skills/local/<name>/          yours
managed-files/
  actions/workflows/, templates/,  --->  .github/, .agents/hooks/,            filled in from
  hooks/, rules/, checks/                .agents/checks/,                     your settings
                                         .claude/rules/helen/
  portals/                         --->  AGENTS.md                            compiled from
                                                                              helen's portals and yours
```

- A **shared skill** is a skill in helen. It contains nothing that is true for only one
  repository, and helen copies it without changes.
- An **extension** is a file in which you write what your repository adds to a shared
  skill, or does differently. The first step of the skill tells the agent to read the
  extension and to follow it where the two differ.
- A **local skill** is a skill that only your repository has. helen links it next to the
  shared skills, so that agents find both, and never changes it.
- A **portal** is a passage of `AGENTS.md`. helen compiles the file from its own portals and
  yours, as [Portals of AGENTS.md](portals.md) describes.
- A **setting** is a value in your `config.toml`. helen fills settings into workflows,
  templates, hooks and checks when it writes them. The scripts of skills read their settings
  when they run.

A skill reads the extension and the settings of the repository that the agent is
changing. They therefore apply even when the agent was started in a helen checkout and
nothing was copied.

## The lock file

`helen.py sync` writes the copies, and records two things in a **lock file**: the commit
of helen that the copies came from, and a hash of each file.

- **The commit fixes the version.** Running `sync` again takes the files from the same
  commit. `sync --update` takes them from the newest commit and records that one.
- **The hashes reveal edits.** `helen.py check` reports a copy whose hash differs from
  the recorded one. It needs no network and no helen checkout, because `sync` also puts
  a copy of `helen.py` in your repository.

The skills have one lock file. Workflows, templates, hooks, rules, checks and portals each have
their own, so you can update the hooks without updating the skills. The copy of `helen.py` is
updated together with the skills.

## Versions

The last two lines of a shared skill are its version and the day of its last change:

```text
_Version: 3_
_Last modified: 2026-12-27_
```

The version goes up by one with each change to the skill or to its scripts. helen as a whole
also has a version, such as `0.2.1`, which goes up when any shared file changes. The lock
files record it. The second number goes up when you may have to do something after the
update, and the commit message in helen then says what.

`sync` prints each version that changed. It refuses in two cases, and `--force` overrides
both:

- **`sync` would go back to an older version.** This can happen when `ref` names an older
  branch, or when a local checkout for `--from` is not up to date.
- **`add` would replace a skill of yours that can be newer.** It compares the date of helen's
  skill with the date at the end of yours, and with the day of the last commit that changed
  yours. If yours is from the same day or later, `add` refuses. Compare the two skills, and
  put what helen's lacks in helen or in an extension. Then use `--force`.

To add a version and a date to your own skills, use the check
[`skill-stamps`](checks.md#skill-stamps).

## Where the files come from

The **source** is the repository that helen copies from. Skills come from helen's branch
`main`. Workflows, templates, hooks, rules and checks come from helen too, unless you name
another GitHub repository or a list in your own repository. [The config
folder](config.md#sources) shows how.

If the other repository belongs to a different owner, you also have to list it in
`trusted`. A workflow can read your repository's secrets and a hook runs on your
computer, so helen makes you confirm that you accept files from that owner.

## Comparing before replacing

A workflow or a hook from helen can replace one that you already have, or change your
settings of Claude Code. In that case `sync` refuses, and you go through these steps:

1. Run `compare`, which prints the differences and a **key**. The key is a hash of your
   files and of the files that would replace them.
2. Read the differences.
3. Run `sync --seen <key>`.

If either side changes after `compare`, the key no longer matches and `sync` refuses
again. `sync` also refuses to replace a file with changes that are not committed, so
that you can always restore the old file from git.

Skills do not have this step, because `sync` never replaces a skill of yours.

## How an agent uses a skill

An agent looks for skills in `.agents/skills/`, where helen puts a link to each one.
Claude Code looks in `.claude/skills`, which helen makes a link to `.agents/skills`. The
agent sees the name and description of each skill, and reads the whole file when a task
matches.

A skill can come with scripts for the steps that are the same every time, such as
creating a worktree. The skill tells the agent which command to run.
