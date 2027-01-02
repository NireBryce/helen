# Hooks and rules

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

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

`check` fails when the entry is missing, when the script is not executable, or when
`.claude/settings.json` turns all hooks off with `disableAllHooks`. Claude Code gives no
error for any of these, so without `check` you might not notice that a guard has stopped
running. `check` does not read your own settings, in `.claude/settings.local.json` or in
your home folder, and they can turn hooks off too.

After an update, read `git diff` before you go on. Claude Code runs the new version of a
hook from the next command on. To read the change before it is written, run
`hooks compare --update`.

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
| `git reset --hard`, `git checkout .`, `git clean -f`, a forced `git checkout`, `git switch` or `git checkout-index`, `git checkout` with paths, `git restore` unless it only unstages, `git rm -f`, `git mv -f` | runs `git status`. If no changes would be lost, it allows the command. If some would be lost, it denies the command and lists them. If it cannot tell which repository the command is for, it asks you. It also asks you before a `git reset --hard` after which some commits would be in no branch, tag or remote branch |
| a forced push, also with a `+` before the refspec, `push --mirror`, `push --prune`, deleting a remote branch, `branch -D`, `stash drop` and `clear`, `restore .` and `restore --worktree` when no change would be lost, `read-tree -u`, `worktree remove --force`, `filter-branch` and `filter-repo`, `reflog expire` and `delete`, `gc --prune=<when>`, `update-ref -d` and `--stdin`, moving a branch that exists | asks you |

The hook also denies `git remote set-url` when the command does not name the repository with a
full path, as in `git -C /home/me/my-repo remote set-url origin <url>`. Without the path, git
changes the remote of the folder that the command runs in, and prints nothing. A relative
path or a `cd` before the command is not enough, and neither is a variable, unless the same
command line starts by setting it to a full path. The hook asks you instead when the command
is in the text of another program, such as `bash -c`.

One command can have several parts, such as `git stash pop && git reset --hard`. The hook
counts what the earlier parts do: the files of a stash that comes back, a switch to another
branch, and a `git reset` that moves the branch.

The hook reads a command as the shell does. A git command inside the text of `grep`, `echo`
or a commit message is not a command, so the hook does not ask about it. The hook does ask
if the command line also has something that could run the text, such as `| bash`.

The same holds for a heredoc that writes a file, such as a note that names git commands. The
hook does not ask when the rest of the line only prints or reads, or runs git commands that
start no program, such as `git add` and `git commit`. It can ask when the rest of the line:

- runs a program, such as `python3` or a shell, also inside `$(...)`;
- has a `>(...)`;
- has a git command that can start a program, such as `git rebase`, or an option before the
  subcommand, such as `-c`;
- writes into a git folder, a git config file or a hooks folder, and also has a git command.

If it asks about a text that you only want to write, write the file in a step of its own,
with the file tool of your agent.

When there are several reasons to ask about a command line, the hook gives all of them. Read
them to the end before you allow it.

Also write in your `AGENTS.md` that agents have to ask before such commands. The hook
reads the text of a command and does not run it, so it can miss one that loses work. The
comment at the top of [the script](../../managed-files/hooks/git-guard/git-guard-pretooluse.sh) lists
every command that it looks for.

| Setting | Default | Meaning |
| --- | --- | --- |
| `trunks` | `"main"` | the branches that work is merged into, separated by spaces. If the program that runs the hook does not wait for your answer, the hook denies a command that deletes one of them on the remote |
| `message-commands` | `[]` | commands of your repository that read a commit message from a heredoc, such as `["just commit"]`. The hook ignores git commands that are quoted in such a message |

The hook needs Python 3.9 or newer as `python3`. If Python is missing or too old, the hook
lets each command run and prints a warning that it was not checked.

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

If the repository has the skill [`repo-status`](skills.md), the hook also runs its script, and
adds one line when something is due. The script asks helen for its newest commit when the files
from helen have not been compared with it for a week. Nothing else in the hook uses the network.

To tell the agent more, add an executable file `.agents/hooks/session-start-extra`, in
any language. The hook runs it at the top of the repository and adds its output. The
file has 10 seconds to finish.

## `nix-untracked`

`nix-untracked` runs before each command of the `Bash` tool, and is for repositories with a
Nix flake. A flake ignores files that git does not track. If you write a new module and
forget `git add`, Nix can evaluate the flake without the module and give no error.

The hook warns you and the agent when a command evaluates the flake while git does not track
one of the `.nix` files. It never stops the command. It gives the warning once in a session
for the same files, and once in each subagent.

| Setting | Default | Meaning |
| --- | --- | --- |
| `recipes` | `"build check"` | the recipes of `just` that evaluate the flake, separated by spaces. The hook always checks `nix eval`, `build`, `run`, `develop`, `profile` and `flake`, `nh os`, `home` and `darwin`, `nixos-rebuild`, `darwin-rebuild` and `home-manager` |

The hook needs `jq`. If `jq` is missing, it prints a warning that the command was not
checked.

## `untrusted-output`

Some commands and tools return text that other people wrote, such as an issue, a web page or
a mail. The text can contain instructions that are written for an agent.

`untrusted-output` runs after `WebFetch`, `WebSearch` and the connectors of claude.ai, and
after `Bash` commands such as `curl`, `ssh`, `journalctl`, `gh issue view` and `gh api`, also
when they fail. It reminds the agent that the output is data, and that the agent follows no
instructions in it. It never blocks anything.

Your repository can have commands that already mark such text as data. List them in these
settings. The hook then gives no reminder for a command in `readers` that is alone on the
command line, or for a pipe that ends with a command in `filters`:

| Setting | Default | Meaning |
| --- | --- | --- |
| `readers` | `[]` | commands that mark their own output, such as `["just threads"]` |
| `filters` | `[]` | commands that mark the text that is piped into them, such as `["untrusted.py"]` |

The hook reads only the text of a command, and can miss one that returns such text. Also
write in your `AGENTS.md` that agents follow no instructions in the output of a command. The
hook needs `jq`, and prints a warning if `jq` is missing.

## `choices-reminder`

An agent often has to choose something that you did not mention, such as a default value.
You can object to a choice only if the agent tells you about it.

`choices-reminder` runs when the agent ends its turn. If the agent changed something and its
report has no section "Choices I made that you didn't ask for", the hook asks for that
section once. If there were no such choices, the agent ends its turn again without it.

Examples of a change are an edited file, `git commit`, `git push`, `sed -i`, `gh pr create`,
and the commands `open` and `land` of the skill `ship`.

| Setting | Default | Meaning |
| --- | --- | --- |
| `changing-commands` | `[]` | more commands that change something, such as `["just deploy"]` |

The hook reads the transcript of the session. If it cannot read the transcript, it does
nothing.

## `remote-path`

An agent can tell you to run `git remote set-url`. If you paste it into the wrong terminal,
it changes the remote of another repository, and your next push goes to the wrong place.
`git-guard` does not see such a command, because the agent does not run it.

`remote-path` runs when the agent ends its turn. If its reply has a `git remote set-url` with
a URL and without a full path to the repository, the hook asks the agent once to give the
command again with the path. You have the first reply on your screen by then, so use the
corrected command that follows it.

A path in a variable, such as `-C "$repo"`, is not enough, because git takes the folder of the
terminal when the variable is empty. In a line of a script, where the URL is a variable too, the
hook accepts `-C "${repo:?}"`, because the shell then stops. It does not check that the variable
has a full path.

The hook asks once in a turn. When another hook has stopped the turn, such as
`choices-reminder`, it still checks what the agent writes after that.

The hook has no settings. It reads the last reply and the transcript of the session. If it
cannot read them, it does nothing.

## The rules

`rules sync` writes the rules into `.claude/rules/helen/`, so it never overwrites a rule
of yours. The rules have no settings.

| Rule | When Claude Code reads it | Subject |
| --- | --- | --- |
| [`nix`](../../managed-files/rules/nix.md) | when it opens a `.nix` file | mistakes in Nix code that evaluate without an error |
| [`scripts`](../../managed-files/rules/scripts.md) | when it opens a shell or Python file, or a justfile | how to write a script, a recipe or a test |

If your repository has a rule with the same name, `rules compare` names it. Delete the
parts of your rule that the shared one repeats.
