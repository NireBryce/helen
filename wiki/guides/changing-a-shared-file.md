# Changing a shared file

_Last modified: 2026-12-26_

You notice a mistake in a skill, a hook or a workflow that helen wrote into your repository.
This page takes the correction to helen, tries it in your repository before it lands, and
brings it back. An edit to the copy itself makes `check` fail, and the next `sync` refuses.

## Contents

- [Decide whether it belongs in helen](#decide-whether-it-belongs-in-helen)
- [Change it and try it](#change-it-and-try-it)
- [Land it and take it back](#land-it-and-take-it-back)
- [When you edited the copy already](#when-you-edited-the-copy-already)

## Decide whether it belongs in helen

Ask whether the change is true and useful in a repository that has never seen yours.

- **Yes**: change helen.
- **No, and it is a skill**: write it in the [extension](writing-an-extension.md).
- **No, and it is a workflow, template or hook**: look for a setting, with
  `helen.py <kind> list` in a helen checkout. When there is none, add one to helen, with the
  present behavior as its default.

helen is public. Leave out the names of machines, accounts and networks.

## Change it and try it

1. In a helen checkout, make a branch in a worktree, and change the file there. For a skill
   that is `plugins/<plugin>/skills/<name>/`, and for the others `actions/workflows/`,
   `templates/`, `hooks/` or `rules/`.
2. Copy it into your repository from that checkout, without a commit:

   ```sh
   python3 .helen/helen.py sync --from <helen worktree>
   python3 .helen/helen.py hooks sync --from <helen worktree>
   ```

   The first line is for skills, and the second for hooks. The other kinds have the same.
3. Use it. `check` says `synced from uncommitted edits` until the change has landed, so that
   you cannot commit this state unnoticed.
4. Run helen's tests: [Developing helen](../internals/developing.md).

Work in helen also has rules of its own, in [`AGENTS.md`](../../AGENTS.md).

## Land it and take it back

Open the pull request in helen. After the merge, run the same `sync` in your repository with
`--update` in place of `--from`. Read `git diff`: `--update` also brings every other change to
that kind of file since your last one.

Do not commit your repository between the commit in helen and its merge. `sync --from` a
checkout without edits records its commit, and `check` passes. When that commit never reaches
helen, for example because the pull request was rebased, nobody else can sync from the lock.
`sync --update` repairs it.

## When you edited the copy already

`check` names the file, and git has the difference:

```sh
git diff -- .helen/skills/remote/
```

Move the change to the right place, by the first section. Then run `sync --force`, which
writes the shared version again.

See also: [the messages of helen](../../book/src/troubleshooting.md) · [the
guides](00-INDEX.md)
