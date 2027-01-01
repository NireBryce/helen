#!/usr/bin/env bash
# Written by `helen.py hooks sync` from this repository's managed-files/hooks/. Edit the
# file there, and run that command: `helen.py check` fails on an edit here.
# PreToolUse hook for the Bash tool. It stops a git command that would discard
# uncommitted work, and asks before one that can lose commits, stashes or branches. It
# backs up the rule to confirm first, and does not replace it. It does not look at the
# name of a branch, because skill `ship` does that.
#
# git_guard.py, beside this file, makes the decision, and its docstring says how. Two
# modules beside it read a part of a command: shell_vars.py reads the variables that the
# command assigns at its start, and heredoc_data.py finds the text of a commit message.
#
# 1. THE STATE OF THE TREE DECIDES about `reset --hard`, `checkout .`, `clean -f`, a forced
#    `checkout`, `switch` or `checkout-index`, `checkout [<tree-ish>] [--] <paths>`, a
#    `restore` that writes files, `rm -f` without --cached, and `mv -f`:
#    - when nothing would be lost, the hook allows the command with no message, except that
#      it asks about a reset that would leave commits in no branch, tag or remote branch;
#    - when something would be lost, the hook denies the command and lists the paths;
#    - when the hook cannot be sure, it asks.
#
# 2. THE HOOK ASKS about a forced push, with an option or a `+` before the refspec, deleting
#    a remote branch, push --mirror and --prune, branch -D, filter-branch and filter-repo,
#    stash drop and clear, `restore .` and `restore --worktree` also in a clean tree,
#    read-tree -u, worktree remove --force, `reflog expire` and `delete`,
#    `gc --prune=<when>`, `update-ref -d` and `--stdin`, and `checkout -B`, `switch -C`, `worktree add -B`, `branch -f`,
#    `update-ref` or a forced `branch -M|-C` onto a branch that exists.
#
#    A harness, which is the program that runs the hook, can take an ask for a yes. There the
#    hook denies each of these, except two steps that skills run as cleanup: deleting a
#    remote branch that is not one of the `trunks`, and removing a worktree.
#    GUARD_ASK_ENFORCED says which kind of harness it is: 0 when it does not enforce an ask,
#    1 when it does. Without the variable, the hook recognizes ZCode by its payload.
#
# 3. THE HOOK DENIES `git remote set-url` until the command names the repository with `-C`
#    or `--git-dir` and a full path. When the `set-url` is only in the text of another
#    program, such as `bash -c`, the hook asks.
#
# This file is a shell script because Claude Code runs the command when its hook fails. When
# Python is missing, too old or stops with an error, this script says that nothing was
# checked, because a silent allow looks the same as a clean check. It writes that JSON
# itself, without Python.
here=${BASH_SOURCE[0]%/*}
if answer=$(python3 -E -s -B "$here/git_guard.py" 2>/dev/null); then
    [ -z "$answer" ] || printf '%s\n' "$answer"
else
    cat >/dev/null
    printf '%s\n' '{"systemMessage":"git-guard: python3 is missing or git_guard.py failed, so this Bash command was NOT checked for destructive git actions. Install Python 3.9 or newer, or run git_guard.py by hand to see its error."}'
fi
exit 0
