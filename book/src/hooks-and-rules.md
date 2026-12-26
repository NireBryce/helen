# Hooks and rules

Both are for Claude Code. A **hook** is a script that Claude Code runs at some moment, for
example before each command. A **rule** is a page that Claude Code reads when it opens a file
of some kind.

```toml
[hooks]
scripts = ["git-guard", "session-start"]

[hooks.git-guard]
trunks = "main"

[rules]
topics = ["nix", "scripts"]
```

[Sharing hooks, rules and templates](shared-files.md) shows them being added to a repository.

## How hooks are installed

`hooks sync` writes the scripts into `.agents/hooks/`, and adds what runs them to
`.claude/settings.json`, or to the file that it links to. It adds an entry only when none runs
the script yet, and leaves every other setting as it is. When you take a hook off the list,
`sync` removes the entry with the script.

`check` fails when the entry is gone or the script is not executable. A guard that does not
run looks the same as one that has nothing to say.

A hook runs only in Claude Code, and only for the tools that its entry names. Under another
harness, shell or tool, it does not run.

## `git-guard`

Stops a git command that would discard uncommitted work, and asks before one that can lose
commits, stashes or branches. It runs before each command of the `Bash` tool.

| Command | What it does |
| --- | --- |
| `git reset --hard`, `git checkout .`, `git clean -f`, a forced `git checkout` or `git switch`, `git checkout` with paths, `git rm -f` | looks at the state of the repository. A clean one: allowed. One with changes that would be lost: denied, with their paths. One that it cannot be sure of: asks |
| a forced push, deleting a remote branch, `branch -D`, `stash drop` and `clear`, `restore` onto the worktree, `worktree remove --force`, `filter-branch`, moving a branch that exists | asks |

It backs up the rule to ask first, and does not replace it. The comment at the top of
[the script](../../hooks/git-guard/git-guard-pretooluse.sh) has the full list.

| Setting | Default | Meaning |
| --- | --- | --- |
| `trunks` | `"main"` | the branches that work lands on, with spaces between them. In a harness that takes an ask for a yes, deleting one of these on the remote is denied |
| `message-commands` | `[]` | commands of the repository that read a commit message from a heredoc, such as `["just commit"]`. The guard then does not take the text of the message for a command |

It needs `jq`. Without it, it says on each command that nothing was checked. The variable
`GUARD_ASK_ENFORCED` tells it which kind of harness runs it: `1` when an ask waits for a
person, and `0` when it does not. Without the variable it takes a harness for the first kind,
unless it recognizes ZCode.

## `session-start`

Tells the agent the state of the repository when a session starts: the machine, the branch,
whether this is the main checkout or a worktree, how many paths have changes, and whether the
checkout is behind the trunk.

When the repository has a folder `.githooks` and git does not use it, it also sets
`core.hooksPath` to that folder, and says so.

| Setting | Default | Meaning |
| --- | --- | --- |
| `trunk` | `"main"` | the branch whose distance from `origin` it reports |

For lines of its own, a repository adds an executable, `.agents/hooks/session-start-extra`, in
any language. It runs at the top of the repository, for 10 seconds at most, and what it prints
is added.

## The rules

Rules go into `.claude/rules/helen/`, beside your own and never over them. They have no
settings.

| Rule | Read with | About |
| --- | --- | --- |
| [`nix`](../../rules/nix.md) | `.nix` files | traps in how Nix reads a file, that evaluate and still do the wrong thing |
| [`scripts`](../../rules/scripts.md) | shell and Python files, and justfiles | how to write a script, a recipe or a test |

When your repository has a rule with the same name, `rules compare` names it. Take out what
both say.
