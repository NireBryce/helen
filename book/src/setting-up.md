# Setting up helen

## What it needs

- Python 3.11 or newer, and git. The scripts use only Python's standard library.
- The GitHub CLI, `gh`, for the scripts of `handoff`, `investigate-bug`, `propose-issue`,
  `ship` and `use-a-worktree`. It has to be signed in to an account that can read the
  repository.
- `jq`, for the hooks.
- `claude`, only for the model passes of `wiki-concepts`, and only when the user chooses
  that. They never run in CI.

## Three ways to use the skills

| Way | Use it when | Your repository gets |
| --- | --- | --- |
| [Copy the skills in](#copy-the-skills-into-a-repository) | the agent starts in the repository, as in a cloud session or an editor | the copies, and a check |
| [Start the agent in helen](#start-the-agent-in-helen) | you want every skill for some work, and no new files | nothing |
| [Install the plugin](#install-the-claude-code-plugin) | you use Claude Code, and want the skills in every repository on your computer | nothing |

Extensions and settings work in all three. Only the first one also gives you workflows,
templates, hooks and rules.

### Copy the skills into a repository

Write `.helen/config.toml` in the repository, with the skills that you want:

```toml
skills = ["use-a-worktree"]
```

Run `sync` from a helen checkout, and commit what it writes:

```sh
git clone https://github.com/NireBryce/helen
python3 helen/scripts/helen.py sync --repo my-repo
```

After that, use the copy of the tool in the repository, `python3 .helen/helen.py`. [A
walk-through](walkthrough.md) shows each step with its output. In a repository that has
skills already, read [Adopting helen](../../wiki/guides/adopting-helen.md) first.

### Start the agent in helen

Clone helen, start the agent there, and name the repository to work on:

```sh
git clone https://github.com/NireBryce/helen
cd helen
claude --add-dir ../my-repo
```

Every shared skill is available. Each one reads the extension from the repository that it
changes.

### Install the Claude Code plugin

```text
/plugin marketplace add NireBryce/helen
/plugin install agent-workflow@helen
```

The skills then have a prefix, such as `agent-workflow:use-a-worktree`. Install only the
plugins that you use. [The skills](skills.md) says which skill is in which.

### In a repository with none of these

An agent can clone helen into a scratch directory, run `python3 scripts/helen.py list`
there, and read the `SKILL.md` that it needs at the path that `list` prints.

## Check the copies in CI

`check` uses no network and only reads, so it can be a step of any job that has the
repository and Python 3.11:

```yaml
- run: python3 .helen/helen.py check
```

Without it, an edit to a copy stays unnoticed until the next `sync` refuses to write over
it. If the repository has one command that runs what CI runs, put `check` in there.

## Take newer versions

Each kind of file moves on its own:

```sh
python3 .helen/helen.py sync --update            # the skills, and helen.py
python3 .helen/helen.py actions sync --update    # the workflows, and the pinned versions
python3 .helen/helen.py templates sync --update
python3 .helen/helen.py hooks sync --update
python3 .helen/helen.py rules sync --update
```

Run the first one first, because it also brings the newest `helen.py`. Then read `git diff`
before you commit. helen makes no releases: `--update` takes the newest commit of `main`,
and what you commit is the version that you use.

## Stop using helen

1. Empty each list in `config.toml`, such as `scripts = []`, and run that kind's `sync`. It
   removes the files, and the entries in the settings of Claude Code.
2. Set `skills = []` and run `sync`, which removes the copies and the links to them.
3. Delete `.helen/`, and the link `.claude/skills` if nothing else uses it. Move what is in
   `skills/local/` to `.agents/skills/` first.

`actions sync` leaves the versions that it set in your own workflows.
