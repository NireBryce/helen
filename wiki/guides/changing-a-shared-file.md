# Changing a shared file

_Last modified: 2026-12-28_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This guide is for correcting a mistake in a skill, workflow, template, hook, rule or
check that helen wrote into your repository. Do not edit the copy: `helen.py check` fails
on an edit, and the next `sync` refuses to run. Make the change in helen, test it in your
repository, and then update your copy.

## Contents

- [Decide whether to change helen](#decide-whether-to-change-helen)
- [Make the change and test it](#make-the-change-and-test-it)
- [Merge it and update your copy](#merge-it-and-update-your-copy)
- [If you already edited the copy](#if-you-already-edited-the-copy)

## Decide whether to change helen

Change helen if the correction is right for every repository. If it is right only for
yours:

- For a skill, write it in the [extension](writing-an-extension.md).
- For a workflow, a template, a hook or a check, look for a setting. In a helen checkout,
  `helen.py <kind> list` prints them, where `<kind>` is `actions`, `templates`, `hooks`
  or `checks`. If there is no setting, add one to helen. Its default should keep the
  current behavior.

helen is public. Do not write the names of your machines, accounts or networks in it.

## Make the change and test it

To change a file in helen, and test it in your repository before the merge:

1. Create a worktree with a new branch in your helen checkout.
2. Change the file there. Skills are in `plugins/<plugin>/skills/<name>/`. The other
   files are in `managed-files/`, in `actions/workflows/`, `templates/`, `hooks/`, `rules/` and
   `checks/`.
   Follow helen's [`AGENTS.md`](../../AGENTS.md).
3. Copy the changed file into your repository. You do not have to commit it in helen
   first:

   ```sh
   python3 .helen/helen.py sync --from <helen worktree>          # for a skill
   python3 .helen/helen.py hooks sync --from <helen worktree>    # for a hook
   ```

4. Use the file in your repository. Until you sync from a commit, `check` fails with
   `synced from uncommitted edits`.
5. Run [helen's tests](../internals/developing.md#run-the-tests).
6. In the helen worktree, run `python3 scripts/stamp.py update` before you commit.

If you copied the file into your repository after step 6 and then give up the change, your
repository has a newer version than helen. To go back to helen's version, run
`sync --update --force`.

## Merge it and update your copy

When the changed file works in your repository, bring the change into helen:

1. Open a pull request in helen, and wait until it is merged.
2. Run the `sync` command from step 3 again, with `--update` instead of
   `--from <helen worktree>`.
3. Read `git diff`. The update can also contain other changes that were made in helen
   since your last one.
4. Commit the result.

Do not commit your repository's copy before the pull request is merged. After
`sync --from` a checkout without uncommitted changes, the lock file names the commit in
your helen branch, and `check` passes. If that commit is never pushed, or the merge
rewrites it, `sync` fails for everybody else with `reference is not a tree`.
`sync --update` repairs the lock file.

## If you already edited the copy

If you edited the copy in your repository, move the edit to the right place:

1. Read your edit with `git diff`.
2. Move it to helen, the extension or a setting, as described
   [above](#decide-whether-to-change-helen).
3. Replace the edited copy with helen's version. Run `sync --force` for a skill, and
   `<kind> sync --force` for any other file, such as `hooks sync --force`.

See also: [helen's messages](../../book/src/troubleshooting.md) · [the
guides](00-INDEX.md)
