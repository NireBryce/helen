# Workflows

`helen.py actions` writes GitHub Actions workflows into `.github/workflows/`, and keeps every
action that the repository uses at an exact commit.

```toml
[actions]
workflows = ["update-flake-lock"]

[actions.update-flake-lock]
base = "main"
```

The commands are in [Commands](commands.md). `source`, `ref` and `trusted` are in [The config
folder](config.md#sources).

## Replacing a workflow that you have

Commit first, then run `actions compare`. A part of what it prints, for a repository that has
an `update-flake-lock.yml` of its own:

```text
.github/workflows/update-flake-lock.yml would be replaced by the one from helen
  only in this repository's:
  - cron: 0 9 * * 1
  - permission: contents: write (every job)
  only in the new one:
  + cron: 17 9 * * 1
  + permission: contents: read (job update)
  named in, so read whether it stays true:
    docs/updates.md:1:`update-flake-lock.yml` runs on Mondays at 09:00 UTC.
.github/workflows/check.yml: actions/checkout v4 -> v7.0.1, another major version
```

For each line with `-`, decide whether the repository relies on it. When it does and there is
a setting for it, set it and compare again. When there is none, keep your own workflow, or
[add a setting to helen](../../wiki/guides/changing-a-shared-file.md).

Then run `actions sync --seen <key>` with the key at the end of the output, and correct the
docs that it named.

## `update-flake-lock`

Opens a pull request each week that updates `flake.lock`. When a run fails, or the token is
about to expire, it opens an issue or adds to the one that is open.

| Setting | Default | Meaning |
| --- | --- | --- |
| `base` | none; it has to be set | the branch that the pull request goes to |
| `flakes` | `["."]` | the directory of each flake. Each one gets a pull request of its own |
| `cron` | `"17 9 * * 1"` | when it runs, in UTC |
| `token` | `"FLAKE_LOCK_TOKEN"` | the name of the secret with the token |
| `branch` | `"update-flake-lock"` | the branch of the pull request. With several flakes, each one that is not at the top adds its directory |
| `issue-title` | `"update-flake-lock needs attention"` | the title of the issue |
| `review` | none | text for the person who reads the pull request |
| `after-update` | none | a command of the repository that runs after each update, for files that have to follow the lock file |
| `auto-merge` | `false` | `true` to let a pull request merge by itself once its required checks pass |

**The token.** Add a fine-grained token for this repository only, with "Contents" and "Pull
requests" read and write, as an Actions secret with the name in `token`. It cannot be the
`GITHUB_TOKEN` that every workflow has: a pull request that this one opens starts no
workflow, so its required checks never report.

**`after-update`** does not get the token. What the command changes goes into the same pull
request, as a second commit. The variable `FLAKE` has the directory of the flake.

**`auto-merge`** needs two things on GitHub: "Allow auto-merge" in the settings, and a rule on
the base branch that requires the checks. Nobody reads the update before it lands, so it is as
safe as those checks.

## Versions of actions

helen keeps one list of actions, each with a full commit and its version, in
[`actions/pins.toml`](../../actions/pins.toml). `actions list` prints it. A tag such as `v4`
can be moved to another commit by whoever owns the action, and a commit cannot.

`actions sync` sets these versions in the workflow that it writes and in your own workflows
too. An action that is not on the list stays as it is, and when it is not at a commit, `sync`
names it under `left to do`. `check` then fails when an action in `.github/workflows/` is not
at a commit, or not at the one in the lock file.

helen looks for new versions each day. It takes a release with the same major version 10 days
after it came out, so that there is time for somebody to find a problem. Another major version
also waits for a person to read it. A release that fixes a security advisory waits only for a
person. Your repository gets them with `actions sync --update`.

**When something else updates your versions**, such as Dependabot, set `pins = false` in
`[actions]`. helen then leaves your own workflows alone. Add the workflow that helen writes to
`exclude-paths` in `dependabot.yml`, because `check` fails on an edit to it.
