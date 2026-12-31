#!/usr/bin/env bash
# Runs factcheck on this checkout of helen, so that nobody has to install it. It takes the
# arguments of factcheck, and runs `check` when there are none.
#
# It uses the first of these that is on PATH:
#   nix       runs the factcheck input of nix/flake.nix.
#   uvx, pipx fetch the commit that .github/workflows/check.yml installs, into a cache.
#   factcheck an installed one, which can be another version than CI's.
# With none of them it exits with 75, and CI still runs the check.
set -u
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd) || exit 1
cd "$root" || exit 1
[ $# -gt 0 ] || set -- check

if command -v nix >/dev/null 2>&1; then
    # The option is for a Nix that does not have flakes turned on.
    exec nix --extra-experimental-features 'nix-command flakes' run "path:$root/nix#factcheck" -- "$@"
fi

if command -v uvx >/dev/null 2>&1 || command -v pipx >/dev/null 2>&1; then
    commit=$(sed -n 's|.*github\.com/NireBryce/factcheck@\([0-9a-f]\{40\}\).*|\1|p' \
        .github/workflows/check.yml)
    if [ -z "$commit" ]; then
        echo "factcheck.sh: found no commit of factcheck in .github/workflows/check.yml" >&2
        exit 1
    fi
    source="git+https://github.com/NireBryce/factcheck@$commit"
    if command -v uvx >/dev/null 2>&1; then
        exec uvx --from "$source" factcheck "$@"
    fi
    exec pipx run --spec "$source" factcheck "$@"
fi

if command -v factcheck >/dev/null 2>&1; then
    echo "factcheck.sh: this is the factcheck on PATH, which can differ from CI's" >&2
    exec factcheck "$@"
fi

echo "factcheck.sh: no nix, uvx, pipx or factcheck on PATH, so nothing was checked" >&2
exit 75
