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

helen can also keep a repo's workflows, and the versions of the actions that they
use. This is new, and as of 2026-12-26 no repo uses it. Add a table to the repo's
`config.toml`:

```toml
[actions]
workflows = ["update-flake-lock"]

[actions.update-flake-lock]
base = "main"
```

Then run `actions sync`, and commit what it writes:

```console
$ python3 .helen/helen.py actions sync
wrote .github/workflows/update-flake-lock.yml
pinned 2 use(s) in .github/workflows/check.yml
synced 1 workflow(s) from helen 4e2c9c9fbd01
left to do: the Actions secret FLAKE_LOCK_TOKEN: a fine-grained token for ...
```

- `helen.py actions list`, in a helen checkout, prints the workflows, their settings
  and the versions.
- `source` in `[actions]` takes the setup from somewhere else: `"owner/name"` for
  another repo, or the path of a `.toml` file in this one. `helen.py --help` has the
  format. A repo of another owner has to be in `trusted`, because a workflow can read
  the repo's secrets.
- The repo's own workflows stay as they are, except that each action gets the version
  that the source has, at a full commit. Set `pins = false` to leave the versions to
  the repo, for example when Dependabot updates them.
- `helen.py check` fails when a workflow from helen was edited, or an action is not
  pinned to a commit.
- helen never changes a setting or a secret on GitHub. `actions sync` prints what is
  left to do there.
- `auto-merge = true` in `[actions.update-flake-lock]` lets each update merge once its
  required checks pass, with nobody reading it first. It is off by default.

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
