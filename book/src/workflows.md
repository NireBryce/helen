# Workflows

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

`helen.py actions` writes GitHub Actions workflows into `.github/workflows/`. It also
sets each action that your workflows use to a fixed commit.

```toml
[actions]
workflows = ["update-flake-lock"]

[actions.update-flake-lock]
base = "main"
```

[Commands](commands.md) describes `actions compare`, `actions sync` and the other commands.
[The config folder](config.md#sources) describes the keys `source`, `ref` and `trusted`.

## Replacing a workflow that you have

To replace a workflow in your repository with one from helen:

1. Commit your workflow. helen refuses to replace a file with uncommitted changes.
2. Run `actions compare`. This is part of its output for a repository that already has a
   file `update-flake-lock.yml`:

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

3. For each line that starts with `-`, decide whether your repository needs that
   behavior. If it does, look for a setting that keeps it, and run `compare` again. If
   there is no setting, keep your own workflow, or [add a setting to
   helen](../../wiki/guides/changing-a-shared-file.md).
4. Run `actions sync --seen <key>`, with the key from the end of the output.
5. Correct the docs that `compare` listed under `named in`.

## `update-flake-lock`

The workflow `update-flake-lock` opens a pull request each week that updates `flake.lock`.
If a run fails, or the token is about to expire, it opens an issue. If its issue is still
open, it adds a comment there.

| Setting | Default | Meaning |
| --- | --- | --- |
| `base` | none; the setting is required | the branch that the pull request goes to |
| `flakes` | `["."]` | the folder of each flake. Each flake gets its own pull request |
| `cron` | `"17 9 * * 1"` | when the workflow runs, in UTC |
| `token` | `"FLAKE_LOCK_TOKEN"` | the name of the Actions secret that contains the token |
| `branch` | `"update-flake-lock"` | the branch of the pull request. If there are several flakes, the workflow adds the folder of each one that is not at the top |
| `issue-title` | `"update-flake-lock needs attention"` | the title of the issue |
| `review` | none | text to add to the description of the pull request |
| `after-update` | none | a command to run after each update, for files that depend on the lock file |
| `auto-merge` | `false` | set it to `true` to merge each pull request when its required checks pass |

**The token.** Create a fine-grained token for this repository, with read and write
access to "Contents" and "Pull requests". Save it as an Actions secret with the name in
`token`. The `GITHUB_TOKEN` that GitHub gives every workflow does not work here: a pull
request that it opens starts no workflows, so the required checks never finish.

**`after-update`.** The changes that the command makes become a second commit in the
same pull request. The command does not have the token. The environment variable `FLAKE`
contains the folder of the flake.

**`auto-merge`.** Turn on "Allow auto-merge" in the settings on GitHub, and add a rule
for the base branch that requires your checks. Nobody reads these updates before they
are merged, so turn this on only if your checks would catch a bad update.

## Versions of actions

The owner of a GitHub action can move a tag such as `v4` to a different commit. helen
therefore uses the full commit, and writes the version in a comment after it. The list
of actions with their commits is [`managed-files/actions/pins.toml`](../../managed-files/actions/pins.toml);
`actions list` prints the versions.

`actions sync` writes these commits into the workflow from helen and also into your own
workflows. If one of your actions is not in helen's list, `sync` does not change it. If
that action has a tag or a branch as its version, `sync` prints it as `left to do`.

`check` reads every workflow in `.github/workflows/`, unless you set `pins = false`. It
fails when the version of an action is not a commit, or when an action from helen's list has
a different commit than the lock file.

helen looks for new versions each day. It takes a release with the same major version 10
days after it came out, so that there is time for somebody to find a problem. A person
has to approve a new major version. A release that fixes a security advisory also needs
approval, but not the 10 days. To get the new versions, run `actions sync --update`.

**If Dependabot updates your actions**, both programs would change the same lines. Set
`pins = false` in `[actions]`, so that helen changes only the workflows that it writes.
Then add those workflows to `exclude-paths` in `dependabot.yml`, because `check` fails
when Dependabot edits them.
