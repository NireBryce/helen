# Hooks and rules

helen has hooks and rules for Claude Code. A **hook** is a script that Claude Code runs
at a certain moment, for example before each shell command. A **rule** is a page that
Claude Code reads when it opens a file that matches a pattern.

```toml
[hooks]
scripts = ["git-guard", "session-start"]

[hooks.git-guard]
trunks = "main"

[rules]
topics = ["nix", "scripts"]
```

[Sharing hooks, rules and templates](shared-files.md) shows how to add them to a repository.

## How hooks are installed

`hooks sync` writes the scripts into `.agents/hooks/`. Claude Code runs a script only if
its settings have an entry for it, so `sync` also adds an entry to
`.claude/settings.json`. If that file is a link, `sync` changes the file that it points
to. It does not add a second entry for a script that already has one, and it does not
change your other settings.

When you remove a hook from the list, `hooks sync` deletes its scripts and its entry.

`check` fails when the entry is missing or the script is not executable. Claude Code
gives no error for a missing entry, so without `check` you might not notice that a guard
has stopped running.

A hook runs only in Claude Code, and only for the tools that its entry names. If an
agent uses another program or another tool to run a command, the hook does not run.
The skill [`guards-without-hooks`](skills.md#agent-workflow) tells an agent how to ask the
hooks by hand.

## `git-guard`

`git-guard` runs before each command of the `Bash` tool. It stops git commands that
would discard uncommitted work, and asks you before git commands that can lose commits,
stashes or branches.

| Command | What the hook does |
| --- | --- |
| `git reset --hard`, `git checkout .`, `git clean -f`, a forced `git checkout` or `git switch`, `git checkout` with paths, `git rm -f` | runs `git status`. If no changes would be lost, it allows the command. If some would be lost, it denies the command and lists them. If it cannot tell which repository the command is for, it asks you |
| a forced push, deleting a remote branch, `branch -D`, `stash drop` and `clear`, `restore` onto the worktree, `worktree remove --force`, `filter-branch`, moving a branch that exists | asks you |

Keep a rule in your `AGENTS.md` that agents ask before such commands. The hook reads
only the text of a command and can miss one. The comment at the top of [the
script](../../hooks/git-guard/git-guard-pretooluse.sh) lists every command that it looks
for.

| Setting | Default | Meaning |
| --- | --- | --- |
| `trunks` | `"main"` | the branches that work is merged into, separated by spaces. If the program that runs the hook does not wait for your answer, the hook denies a command that deletes one of them on the remote |
| `message-commands` | `[]` | commands of your repository that read a commit message from a heredoc, such as `["just commit"]`. The hook ignores git commands that are quoted in such a message |

The hook needs `jq`. If `jq` is missing, the hook lets each command run and prints a
warning that it was not checked.

Some programs continue without an answer when a hook asks. For those, the hook denies
most of the commands that it would otherwise ask about. It recognizes ZCode as such a
program. For any other one, set the environment variable `GUARD_ASK_ENFORCED` to `0`.

## `session-start`

`session-start` runs when a session starts, and tells the agent the state of the
repository: the name of the machine, the branch, whether the checkout is a worktree, and
how many files have changes. On the branch `trunk`, it also says how many commits the
checkout is behind `origin`.

If the repository has a folder `.githooks` and the git setting `core.hooksPath` is
empty, the hook sets it to `.githooks`, so that git runs the hooks in that folder. It
tells the agent that it did.

| Setting | Default | Meaning |
| --- | --- | --- |
| `trunk` | `"main"` | the branch that work is merged into |

To tell the agent more, add an executable file `.agents/hooks/session-start-extra`, in
any language. The hook runs it at the top of the repository and adds its output. The
file has 10 seconds to finish.

## The rules

`rules sync` writes the rules into `.claude/rules/helen/`, so it never overwrites a rule
of yours. The rules have no settings.

| Rule | When Claude Code reads it | Subject |
| --- | --- | --- |
| [`nix`](../../rules/nix.md) | when it opens a `.nix` file | mistakes in Nix code that evaluate without an error |
| [`scripts`](../../rules/scripts.md) | when it opens a shell or Python file, or a justfile | how to write a script, a recipe or a test |

If your repository has a rule with the same name, `rules compare` names it. Delete the
parts of your rule that the shared one repeats.
