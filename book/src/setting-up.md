# Setting up helen

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This chapter lists the programs that helen needs, and compares the ways to use its skills.
It also shows how to check the copied files in CI, how to update them, and how to remove
helen from a repository.

## What it needs

- Every script of helen needs **Python 3.11 or newer, and git**. The scripts use no
  Python packages.
- The scripts of the skills `handoff`, `investigate-bug`, `propose-issue`, `ship` and
  `use-a-worktree` need **`gh`**, the GitHub CLI. Sign it in to an account that can read
  the repository. `ship` also opens and merges pull requests, so it needs an account that
  can write to the repository.
- The hooks `nix-untracked` and `untrusted-output` need **`jq`**.
- One optional part of the skill `wiki-concepts`, in which a small model checks
  definitions, needs **`claude`**. The skill asks before it uses the model, and never
  uses it in CI.

## Three ways to use the skills

Choose one of these ways to give your agents helen's skills:

| Way | When to use it | What it adds to your repository |
| --- | --- | --- |
| [Copy the skills in](#copy-the-skills-into-a-repository) | agents start in the repository, for example in a cloud session or an editor | the copies, and a check that they are unchanged |
| [Start the agent in helen](#start-the-agent-in-helen) | you want every skill for a while, without adding files | nothing |
| [Install the plugin](#install-the-claude-code-plugin) | you use Claude Code, and want the skills in every repository on your computer | nothing |

You can write extensions and settings with all three. To get workflows, templates, hooks,
rules, checks and portals, you have to use the first way.

### Copy the skills into a repository

List the skills that you want in `.helen/config.toml` in your repository:

```toml
skills = ["use-a-worktree"]
```

Run `sync` from a helen checkout, and commit the files that it writes:

```sh
git clone https://github.com/NireBryce/helen
python3 helen/scripts/helen.py sync --repo my-repo
```

`sync` puts a copy of `helen.py` in the repository. For later commands, run that copy:
`python3 .helen/helen.py`.

[A walk-through](walkthrough.md) shows these steps with their output. If your repository already
has skills, read [Adopting helen](../../wiki/guides/adopting-helen.md) first.

### Start the agent in helen

Clone helen, start the agent there, and give it access to your repository:

```sh
git clone https://github.com/NireBryce/helen
cd helen
claude --add-dir ../my-repo
```

The agent then has every shared skill. Each skill reads the extension in the repository
that the agent changes.

### Install the Claude Code plugin

Type these commands in Claude Code. They install one of helen's plugins:

```text
/plugin marketplace add NireBryce/helen
/plugin install agent-workflow@helen
```

Claude Code puts the name of the plugin before the name of the skill, as in
`agent-workflow:use-a-worktree`. helen has several plugins; [The skills](skills.md)
shows which skills each one contains.

### Use one skill without setting anything up

An agent can clone helen into a scratch directory and run
`python3 scripts/helen.py list` there. The output has the path of each `SKILL.md`, and
the agent can read the one that it needs.

## Check the copies in CI

Add this step to a job that checks out the repository and has Python 3.11 or newer:

```yaml
- run: python3 .helen/helen.py check
```

The step fails when somebody edited a file that helen wrote. It needs no network and
changes no files. If your repository has a command that runs all of its checks, add
`helen.py check` to that command.

## Take newer versions

This command updates everything that `config.toml` lists, and `helen.py` itself:

```sh
python3 .helen/helen.py sync --all --update
```

If `sync` would change a file that helen did not write, that kind of file is not updated,
and the last line names it. Run `compare` for it, as in [Sharing hooks, rules and
templates](shared-files.md).

You can also update one kind and leave the others at their commit:

```sh
python3 .helen/helen.py sync --update            # the skills, and helen.py
python3 .helen/helen.py actions sync --update    # the workflows, and the versions of actions
python3 .helen/helen.py templates sync --update
python3 .helen/helen.py hooks sync --update
python3 .helen/helen.py rules sync --update
python3 .helen/helen.py checks sync --update
python3 .helen/helen.py portals sync --update
```

`--update` takes the newest commit of helen's branch `main`. It does not take the newest
[release](https://github.com/NireBryce/helen/releases).
`sync` prints the [version](how-it-works.md#versions) of each skill that changed. Read `git
diff` before you commit, to see what changed.

## Stop using helen

To remove helen from your repository:

1. Empty the lists of files in `config.toml`: set `workflows`, `files`, `scripts`, `topics`
   and `names` to `[]`. Delete the tables with the settings of one file, such as
   `[hooks.git-guard]`. The next step refuses if `config.toml` has settings for a file that
   is not listed.
2. Run `sync` for workflows, templates, hooks, rules and checks. It deletes the files, and
   removes the entries of the hooks from the settings of Claude Code.
3. If you use portals, set `agents = []`, and run `portals sync`. Your `AGENTS.md` stays as it
   is, and you can delete the comments that mark the portals.
4. Set `skills = []`, and run `helen.py sync`. It deletes the copies of the skills and
   the links to them.
5. Move the skills in `.helen/skills/local/` to `.agents/skills/`, and replace the links
   there.
6. Delete `.helen/`. Delete the link `.claude/skills` if you have no other skills.

helen does not undo the versions of actions that `actions sync` set in your own
workflows.
