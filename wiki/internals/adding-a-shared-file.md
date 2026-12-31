# Adding a workflow, template, hook, rule or check

_Last modified: 2026-12-29_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page gives the steps for adding a file that `helen.py` writes into other
repositories, and for adding a setting to one. [`AGENTS.md`](../../AGENTS.md) has more
rules, in its sections about the folders of `managed-files/`.

## Contents

- [Where the file goes](#where-the-file-goes)
- [Add the file](#add-the-file)
- [Add a setting](#add-a-setting)
- [Check it](#check-it)
- [Replace the copies in other repositories](#replace-the-copies-in-other-repositories)

## Where the file goes

The type of a shared file decides its path in helen and in the other repository:

| File | Path in helen | Path in the other repository |
| --- | --- | --- |
| workflow | `managed-files/actions/workflows/<name>.yml` | `.github/workflows/<name>.yml` |
| template | `managed-files/templates/<name>.md` or `.yml` | the path in its `#: path:` line |
| hook | `managed-files/hooks/<name>/`, with all the scripts that it needs | the path in the `#: path:` line of each script |
| rule | `managed-files/rules/<name>.md` | `.claude/rules/helen/<name>.md` |
| check | `managed-files/checks/<name>.py` | the path in its `#: path:` line, in `.agents/checks/` |
| portal | `managed-files/portals/<name>.md` | a passage of `AGENTS.md` |

People write `<name>` in their `config.toml`. Use only lower-case letters, digits and
hyphens.

## Add the file

To add a file that `helen.py` writes into other repositories:

1. Compare the versions that other repositories have now, and combine their corrections.
   If only one repository needs a behavior, make it a setting. Look for other work on the
   same file too, as in step 1 of
   [`move-skill-to-helen`](../../.agents/skills/move-skill-to-helen/SKILL.md).
2. Add an `#: about:` line with a short description, which `list` prints. [Setting
   lines](setting-lines.md) explains all the lines that start with `#:`.
3. Add what this type of file needs:
   - In a workflow, write `@helen` as the version of each action, and add the action to
     `managed-files/actions/pins.toml`.
   - In a hook, add an `#: on:` line to the script that Claude Code should run. Leave
     the line out of scripts that only help that one.
   - In a portal, put each rule in a [nested portal](../../book/src/portals.md#change-a-rule-of-a-shared-portal)
     with the name `<portal>.<rule>`. Copy the wording from the file where the rule was before,
     so that git can tell how old it is.
   - In a rule, start with `paths:`, and keep the text short. Claude Code reads the
     whole rule for every file that matches.
4. If a person has to do something on GitHub, such as adding a secret, describe it in a
   `#: needs:` line.
5. Write tests. Test a hook in the form that `sync` writes, with its settings filled in.
   `tests/test_git_guard.py` is an example.
6. Describe the file and its settings in the book, in
   [Workflows](../../book/src/workflows.md), [Templates](../../book/src/templates.md),
   [Hooks and rules](../../book/src/hooks-and-rules.md),
   [Checks](../../book/src/checks.md) or [Portals of AGENTS.md](../../book/src/portals.md).
7. Run `compare --from <your helen checkout>` in a clone of a repository that already
   has its own version.

## Add a setting

Follow these rules when you add a setting to a shared file:

- Choose a default that keeps the current behavior. Otherwise the next update changes
  every repository that uses the file.
- Use an ordinary setting if the value can reach a shell. helen then refuses characters
  that have a special meaning there. Use a `text` setting only where no shell expands the
  value, such as in a comment, or in a heredoc whose end word is in quotes. The setting
  `after-update` of `update-flake-lock` is an exception, because its value is a command to
  run.
- In YAML, write the placeholder `@name@` as the whole value and without quotes, as in
  `description: @description@`. helen then adds the quotes, and a colon in the value is
  safe.

## Check it

Write the shared file into a temporary repository, and read it there. For a workflow, also
run `actionlint`, because helen's tests do not:

```sh
python3 scripts/helen.py actions sync --repo <temporary repository> --from .
actionlint <temporary repository>/.github/workflows/<name>.yml
```

If the file replaces one that a repository has, run that repository's own tests on the new
one, in a copy of the repository. For a script, also do the comparison in step 6 of
`move-skill-to-helen`.

Check every new or changed file for private names, as in step 7 of `move-skill-to-helen`.

In the pull request, say what you tested. "The tests pass" does not mean that a workflow
ran on GitHub, or that Claude Code ran a hook.

## Replace the copies in other repositories

After the merge, replace the file in each repository that has its own version of it:

1. Add the file to `config.toml`, with a setting for each behavior that was special there.
   To find the values of a setting that lists commands, such as the recipes that a hook
   looks for, try each command of the repository. A search of its text can miss one.
2. Run `compare --update`, read all of it, and then `sync --update` with the key that it
   prints.
3. Delete the old file if it was in another place, and its tests. Read those tests first:
   keep the ones that test something else, such as a git hook of the repository that calls
   the file.
4. Search for the name of the old file in every file that git tracks. Correct the recipes,
   the CI steps, the git hooks and the docs. A doc that says what helen writes can be out of
   date too.
5. Run the checks of the repository. Then make the file fail, or warn, once on purpose.

See also: [setting lines](setting-lines.md) · [changing helen](00-INDEX.md)
