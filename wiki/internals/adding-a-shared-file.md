# Adding a workflow, template, hook or rule

_Last modified: 2026-12-26_

This page gives the steps for a new file that `helen.py` writes into other repositories, and for
a new setting in one that is there. The rules are in [`AGENTS.md`](../../AGENTS.md), in the
sections about `actions/`, `hooks/` and `rules/`, and `templates/`.

## Contents

- [Where it goes](#where-it-goes)
- [Steps](#steps)
- [Add a setting](#add-a-setting)
- [Check it](#check-it)

## Where it goes

| Kind | In helen | Written to |
| --- | --- | --- |
| workflow | `actions/workflows/<name>.yml` | `.github/workflows/<name>.yml` |
| template | `templates/<name>.<ending>` | what its `#: path:` line says |
| hook | `hooks/<name>/`, with every file that it needs | `.agents/hooks/`, by the `#: path:` line of each file |
| rule | `rules/<name>.md` | `.claude/rules/helen/<name>.md` |

The name of the file or folder is what a repository writes in its list, in small letters,
digits and hyphens.

## Steps

1. **Compare the copies** that repositories have now. Each can have something that the others
   lack. What only one needs becomes a setting.
2. **Write the file** with an `#: about:` line, which `list` prints. Then add the
   [lines](setting-lines.md) that its kind needs:
   - A workflow writes the version of each action as `@helen`, and each action has an entry in
     `actions/pins.toml`.
   - A hook has `#: on:` in the script that Claude Code runs. A file beside it without that line
     is a helper.
   - A rule starts with `paths:`, and is short, because Claude Code reads all of it for each
     file that matches.
3. **Say what a person has to do on GitHub**, with `#: needs:`. helen never does it.
4. **Write the tests.** A hook is tested as `sync` writes it, with its settings filled in.
   `tests/test_git_guard.py` is an example.
5. **Add it to the book**: [workflows](../../book/src/workflows.md),
   [templates](../../book/src/templates.md) or [hooks and
   rules](../../book/src/hooks-and-rules.md).
6. **Try it** on a clone of a repository that has a file of its own for this, with
   `compare --from <this checkout>`.

## Add a setting

- Its default keeps what the file did before, so that nothing changes for a repository that
  takes the newest version.
- Choose the kind by where the value goes. A plain setting refuses each sign that means
  something in YAML or a shell. `text` accepts nearly everything, so use it only where no shell
  reads it, or in a comment.
- Put `@name@` as the whole value of a YAML key where you can, without quotes. It is then written
  as JSON, so that a colon in it is safe.

## Check it

Have `sync` write it into a throwaway repository, and look at the result there. For a workflow,
run `actionlint` on it, because no test here does:

```sh
python3 scripts/helen.py actions sync --repo <throwaway> --from .
actionlint <throwaway>/.github/workflows/<name>.yml
```

A workflow has not run until it ran on GitHub, and a hook not until Claude Code started it. Say in
the pull request which of these you saw.

See also: [setting lines](setting-lines.md) · [inside helen](00-INDEX.md)
