#!/usr/bin/env bash
#: about: warns when a command evaluates a flake and git does not track a .nix file
#: path: .agents/hooks/nix-untracked-guard-pretooluse.sh
#: on: PreToolUse Bash 30
#: recipes = "build check"
# PreToolUse hook for the Bash tool. A flake in a git repository ignores files that git
# does not track, so a new module does not exist for Nix, and Nix does not say so. This
# hook warns before a command that evaluates the flake while such a .nix file exists.
#
# It only warns, because an untracked file can be on purpose, and the command does no harm.
# It gives the warning once in a session for the same files, and once in each subagent,
# because a subagent does not see what the session was told. When the list of untracked files
# changes, it warns again. It keeps its state in a file in XDG_RUNTIME_DIR, or in /tmp.
#
# It decides from the text of the command. `nix eval`, `build`, `run`, `develop`, `profile` and
# `flake`, `nh os`, `home` and `darwin`, `nixos-rebuild`, `darwin-rebuild`, `home-manager`,
# and `just` with one of the `recipes` count. `echo nix eval` counts too, because one warning
# too many does no harm. `nix fmt` and `nix shell` do not count, because they do not evaluate
# the flake of this repository.
#
# It needs jq.
set -euo pipefail

if ! command -v jq >/dev/null 2>&1; then
    cat >/dev/null
    printf '%s\n' '{"systemMessage":"nix-untracked-guard: jq not on PATH, so this command was NOT checked for untracked .nix files. Install jq to re-arm the hook."}'
    exit 0
fi

recipes="@recipes@"
input=$(cat)
command=$(jq -r '.tool_input.command // empty' <<<"$input")
command=${command//\\$'\n'/ }     # a command over several lines is one line for grep

# Options can come before the subcommand of `nix`, and `name=value` before a recipe.
nix_re='\bnix([[:space:]]+-[^[:space:]]+([[:space:]]+[^-[:space:]][^[:space:]]*){0,3})*[[:space:]]+(eval|build|run|develop|profile|flake)\b'
nh_re='\bnh[[:space:]]+(os|home|darwin|d)\b|\b(nixos-rebuild|darwin-rebuild|home-manager)[[:space:]]+[a-z-]'
just_re="\\bjust([[:space:]]+[A-Za-z_][A-Za-z0-9_-]*=[^[:space:]]*)*[[:space:]]+(${recipes// /|})([^[:alnum:]_-]|\$)"
grep -qE "$nix_re|$nh_re|$just_re" <<<"$command" || exit 0

# Look in the folder that the command runs in, so that the hook is right in a worktree too.
cwd=$(jq -r '.cwd // empty' <<<"$input")
[ -n "$cwd" ] || cwd="${CLAUDE_PROJECT_DIR:-.}"
root=$(git -C "$cwd" rev-parse --show-toplevel 2>/dev/null) || exit 0
untracked=$(git -C "$root" ls-files --others --exclude-standard -- '*.nix')
[ -n "$untracked" ] || exit 0

session=$(jq -r 'if .session_id then [.session_id, .agent_id // empty] | join("-") else empty end' <<<"$input")
session=${session//[^A-Za-z0-9_-]/}
if [ -n "$session" ]; then
    state="${XDG_RUNTIME_DIR:-/tmp}/nix-untracked-guard-$session"
    fingerprint=$(cksum <<<"$untracked")
    if [ -f "$state" ] && [ "$(cat "$state")" = "$fingerprint" ]; then
        exit 0
    fi
    printf '%s\n' "$fingerprint" 2>/dev/null >"$state" || true
fi

# The systemMessage reaches only the person, and additionalContext only the agent.
jq -n --arg count "$(grep -c . <<<"$untracked")" --arg first "${untracked%%$'\n'*}" '
    ("UNTRACKED .nix FILES (" + $count + ", e.g. " + $first + "): a flake ignores files that git does not track, so Nix does not see them. Run git add before you trust the result.") as $message
    | { systemMessage: ("⚠️  " + $message),
        hookSpecificOutput: { hookEventName: "PreToolUse", additionalContext: $message } }'
