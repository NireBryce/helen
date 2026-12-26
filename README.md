# helen

Agent skills that work in any repo, with the scripts they run.

A skill is a `SKILL.md` file that a coding agent loads when a task matches it.
helen's skills are developed for use across several repos. Each repo keeps
only what is specific to it: an extension to a shared skill, or a skill no
other repo needs.

## Status

helen is new. As of 2026-12-25 it has these skills:

| Plugin | Skill | For |
| --- | --- | --- |
| `agent-workflow` | `use-a-worktree` | doing work that branches or commits in its own git worktree |
| `agent-workflow` | `git-archaeology` | finding the commit that changed something, through renames |
| `agent-workflow` | `boyscouting` | fixing something small beside a change, and leaving the rest alone |
| `agent-workflow` | `propose-issue` | drafting an issue for a bug found along the way, and asking before filing it |
| `agent-workflow` | `fact-hygiene` | writing facts, dates and cross-references that do not go stale |
| `agent-workflow` | `investigate-bug` | taking a reported bug from a search for a record to a failing test and a fix |
| `agent-workflow` | `ship` | landing work through a pull request, one question to the user, the merge and the cleanup |
| `agent-workflow` | `handoff` | handing work to a fresh session through a pull request, and picking one up |
| `agent-workflow` | `boyscouting-all` | sweeping a whole repo for small cleanups, in one scoped change |
| `agent-workflow` | `task-report` | keeping long evidence in a file while its task is open |
| `agent-workflow` | `planted-defects` | showing that a checker still catches what it should |
| `nix-flakes` | `new-flake-input` | adding or bumping one flake input, and proving its check runs |
| `docs-hygiene` | `explain-tricky-code` | writing comments that teach code whose design is hard to follow |
| `docs-hygiene` | `docs-sync` | correcting the docs that a change made false, in the same change |
| `docs-hygiene` | `new-wiki-page` | creating a wiki page in the right form, and linking it |
| `docs-hygiene` | `wiki-history-sweep` | moving the story of a solved problem off a wiki page |
| `docs-hygiene` | `wiki-concepts` | keeping a page of new concepts and a glossary, and checking them |
| `docs-hygiene` | `wiki-fact-check` | checking a chosen set of docs against the code, with agents that only read |
| `docs-hygiene` | `docs-audit-all` | auditing every doc of a repo, with agents that each own some files |
| `docs-hygiene` | `trim-docs` | tightening docs without losing a fact or breaking what links to them |

The first move of skills from `NireBryce/nixos-configs` finished on 2026-12-25.
A skill is added when more than one repo would use it.

The scripts need Python 3.11 or newer and git. Those of `handoff`,
`investigate-bug`, `propose-issue`, `ship` and `use-a-worktree` also use the
GitHub CLI, `gh`, signed in to an account that can read the repo.
`wiki-concepts` can call `claude`, only when the user chooses that, and never in CI.

## Three ways to use the skills

**Start the agent in helen.** Clone it, start the agent there, and name the
repo to work on. Every shared skill is available, and each one reads the
extension kept in the repo it is changing.

```sh
git clone https://github.com/NireBryce/helen
cd helen
claude --add-dir ../my-repo
```

**Copy skills into a repo.** Use this when the agent starts in the repo itself,
as in a cloud session or an editor. Write `.helen/config.toml` in the repo:

```toml
skills = ["use-a-worktree"]
```

Then run sync from a helen checkout, and commit what it writes:

```console
$ python3 scripts/helen.py sync --repo ../my-repo
linked .agents/skills/use-a-worktree
linked .claude/skills
synced 1 skill(s) from helen f9427d4c1b2a
```

**Install the Claude Code plugin.** Skills are then named with a prefix, such
as `agent-workflow:use-a-worktree`.

```text
/plugin marketplace add NireBryce/helen
/plugin install agent-workflow@helen
```

An agent in a repo with none of these can clone helen into a scratch
directory, run `python3 scripts/helen.py list` there for the path of each
`SKILL.md`, and read the one it needs.

## The config folder in a repo

The folder is `.helen/` or `.agents/.helen/`, whichever the repo prefers. A
repo that has both gets an error.

| Path in the folder | Written by | Holds |
| --- | --- | --- |
| `config.toml` | you | which shared skills to copy, and settings their scripts read |
| `skills/extensions/<name>.md` | you | what this repo adds to the shared skill `<name>` |
| `skills/local/<name>/` | you | a skill only this repo has |
| `skills/remote/<name>/` | sync | an exact copy of a shared skill |
| `lock.json` | sync | the helen commit the copies came from, and their hashes |
| `actions-lock.json` | actions sync | the same for the workflows, with the versions |
| `templates-lock.json` | templates sync | the same for the templates of pull requests and issues |
| `hooks-lock.json`, `rules-lock.json` | hooks sync, rules sync | the same for the hooks and the rules of Claude Code |
| `helen.py` | sync | a copy of the tool, so the repo can check itself |

`sync` links the remote and local skills into `.agents/skills/`. Extensions and
settings are read from the repo being changed, so they also work when the agent
starts in helen and nothing has been copied.

This `config.toml` tells `use-a-worktree` where branches start:

```toml
skills = ["use-a-worktree"]

[use-a-worktree]
base = "origin/develop"
protected = ["release"]
```

To check the copies, for example in CI:

```console
$ python3 .helen/helen.py check
ok: 1 shared, 0 local
```

`check` fails when a copy was edited, a link is missing, an extension names a
skill the repo does not list, or the repo has a `.claude/skills` of its own that
does not lead to every skill.

To add one more skill, run `add` in the repo. It edits the list in
`config.toml`, removes the repo's own skill of that name if it has one, and
syncs:

```console
$ python3 .helen/helen.py add git-archaeology
added git-archaeology to .helen/config.toml
removed .agents/skills/git-archaeology; to read it, run git show HEAD:.agents/skills/git-archaeology/SKILL.md
linked .agents/skills/git-archaeology
synced 2 skill(s) from helen f9427d4c1b2a
left to do: compare the old skill with the shared one, and put what is
true only in this repository in .helen/skills/extensions/git-archaeology.md
left to do: find what names the old files: git grep -n -e git-archaeology
```

It refuses when the old skill has a file that the last commit does not hold.

To move to helen's newest commit, run `python3 .helen/helen.py sync
--update`. To try an edit before it lands in helen, run sync with `--from
<your helen checkout>`; `check` fails until the edit is committed there and
synced again.

## GitHub Actions in a repo

helen can write a repo's shared workflows, and keep every action in the repo at an
exact version. As of 2026-12-26 it has one workflow, `update-flake-lock`.

**1. Say what you want**, in the repo's `config.toml`:

```toml
[actions]
workflows = ["update-flake-lock"]

[actions.update-flake-lock]
base = "main"
```

`helen.py actions list`, in a helen checkout, prints each workflow and its settings.

**2. See what would change.** A repo that has workflows can rely on what they do, so
helen compares them first and changes nothing:

```console
$ python3 .helen/helen.py actions compare
.github/workflows/update-flake-lock.yml would be replaced by the one from helen
  only in this repository's:
  - cron: 0 9 * * 1
  - permission: contents: write (every job)
  only in the new one:
  + cron: 17 9 * * 1
  + permission: contents: read (job update)
  named in, so read whether it stays true:
    docs/updates.md:12:`update-flake-lock.yml` runs on Mondays at 09:00
.github/workflows/check.yml: actions/checkout v4 -> v7.0.1, another major version
To go on, run actions sync
with the same options and --seen 4ab2ac6d7a
```

To keep a behavior, set it in `[actions.update-flake-lock]` and compare again.

**3. Write it**, and commit the result:

```sh
python3 .helen/helen.py actions sync --seen 4ab2ac6d7a
```

It prints what is left to do on GitHub, such as adding a secret. helen never changes a
setting or a secret itself. From then on, `helen.py check` fails when somebody edits the
workflow, or uses an action that is not at an exact commit.

Other choices, all in `[actions]`:

| Setting | Does |
| --- | --- |
| `source = "owner/name"` | takes the workflows from another repo. One of another owner has to be in `trusted` too, because a workflow can read the repo's secrets |
| `source = "file.toml"` | takes them from a file in this repo. `helen.py --help` has its format |
| `pins = false` | leaves the versions in the repo's own workflows to the repo, for example when Dependabot updates them. Then add the workflow that helen writes to `exclude-paths` in `dependabot.yml`, because `check` fails on an edit to it |

`after-update` in `[actions.update-flake-lock]` is a command of the repo that runs after
each update, for files that have to follow the lock file. It does not get the token. What it
changes goes into the same pull request, as a second commit.

helen looks for new versions of the actions each day. It takes a release with the same
major version 10 days after it came out. Another major version waits for a person too, and
a release that fixes a security advisory waits only for a person. A repo gets them with
`helen.py actions sync --update`.

`auto-merge = true` in `[actions.update-flake-lock]` lets each update merge once its
required checks pass, with nobody reading it first. It is off by default.

## Templates for pull requests and issues

`helen.py templates` does the same for the text of a new pull request and the forms for
issues. `compare`, `--seen` and `check` work as above.

```toml
[templates]
files = ["pull-request", "bug-report", "issue-config"]

[templates.pull-request]
risk = "docs/risk.md"          # adds the section "Risk and impact"

[templates.bug-report]
stages = ["it does not build", "it runs, and does the wrong thing"]
fields = """
- type: input
  id: version
  attributes:
    label: Version"""
```

- What a repo has to ask for itself goes into settings such as `fields`, so a correction
  to the shared part reaches every repo and its own questions stay.
- A form that is not listed is not touched.
- GitHub reads templates only from the default branch.

To see what differs in several repos at once, repeat `--repo`:

```sh
python3 scripts/helen.py templates compare --repo ../one --repo ../two
```

## Hooks and rules of Claude Code

A hook is a script that Claude Code runs at some moment, for example before each command.
A rule is a page that it reads when it opens a file of some kind.

```toml
[hooks]
scripts = ["git-guard"]

[hooks.git-guard]
trunks = "main"

[rules]
topics = ["nix", "scripts"]
```

`helen.py hooks` and `helen.py rules` have the same `list`, `compare`, `sync` and `check`.

- `git-guard` stops a git command that would discard uncommitted work, and asks before one
  that can lose commits, stashes or branches. It needs `jq`.
- `session-start` tells the agent the state of the repo when a session starts: branch,
  worktree, changes, and whether the checkout is behind `trunk`. It also turns on the git
  hooks in `.githooks`, when the repo has that folder. For lines of its own, a repo adds an
  executable, `.agents/hooks/session-start-extra`.
- `hooks sync` adds the entry to `.claude/settings.json` and leaves the rest of the file
  alone. `check` fails when the entry is gone.
- Rules go into `.claude/rules/helen/`, beside the repo's own.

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

## Working on helen

```sh
python3 -m unittest discover -t . -s tests
```

`AGENTS.md` has the rules for adding a skill. To move one here from another
repo, start an agent in helen and ask it to use `move-skill-to-helen`. That
repo lists the names that must not be published in its `config.toml`:

```toml
[move-skill]
private = ["myhost", "myaccount"]
```

## License

helen is licensed under the [Apache License 2.0](LICENSE).
