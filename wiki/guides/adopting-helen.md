# Adopting helen

_Last modified: 2026-12-28_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This guide is for a repository that already has skills, hooks or workflows. It replaces
them with helen's versions one at a time, so that you can review and revert each change
separately. If your repository has none of these, the book's
[walk-through](../../book/src/walkthrough.md) is enough.

## Contents

- [Before you start](#before-you-start)
- [Set helen up without any skill](#set-helen-up-without-any-skill)
- [Add the check to CI](#add-the-check-to-ci)
- [Replace one skill](#replace-one-skill)
- [Replace the other skills](#replace-the-other-skills)
- [Add rules, templates, hooks and workflows](#add-rules-templates-hooks-and-workflows)
- [Tell your agents about the copies](#tell-your-agents-about-the-copies)

## Before you start

- Commit all your changes. helen refuses to replace a file with uncommitted changes.
- Check whether `.claude/skills` is a folder or a link. helen puts links to its skills
  in `.agents/skills/`, but Claude Code reads only `.claude/skills`. If `.claude/skills` is a
  folder, move its skills to `.helen/skills/local/` and delete it. `sync` then creates a link
  from `.claude/skills` to `.agents/skills`.
- Compare your skills with [helen's skills](../../book/src/skills.md). `add` replaces a
  skill of yours only if the names are the same. If helen has your skill under a
  different name, delete yours in the commit that adds helen's.

## Set helen up without any skill

Create `.helen/config.toml` with this line:

```toml
skills = []
```

Run `sync` from a helen checkout, and commit the files that it writes, together with any
skills that you moved:

```sh
python3 helen/scripts/helen.py sync --repo my-repo
```

The repository now has `helen.py` and a lock file, but no skill from helen.

## Add the check to CI

Add `python3 .helen/helen.py check` to the command that runs all of your checks, or as a
step in your CI workflow. If you do this before you add the first skill, every copy is
checked from the start.

To test the check, add an empty line at the end of `.helen/helen.py` and run the command.
It should print `edited: helen.py`. Undo the change with
`git checkout -- .helen/helen.py`.

## Replace one skill

Start with a skill that your agents use often, so that you find mistakes in the new
setup soon.

1. Run `python3 .helen/helen.py add <skill>`. It removes your version, and prints the
   command that shows it again.
2. Compare your old version with the shared skill. For each line that only your version
   has, use this table:

   | The line | What to do with it |
   | --- | --- |
   | has a value that a script reads, such as the name of a branch | set it in the skill's table in `config.toml`; see the [settings](../../book/src/skills.md#settings) |
   | is true only for this repository | write it in the [extension](writing-an-extension.md) |
   | is true for every repository | [add it to helen](changing-a-shared-file.md), and keep it in the extension until then |
   | repeats the shared skill in different words | drop it |

3. Search for references to the old files with the `git grep` command that `add`
   printed. Update the recipes, hooks, CI steps and docs that it finds. If your old skill
   had scripts or tests outside its folder, delete the ones that the shared skill
   replaces, because `add` leaves them.
4. Search for places that refer to a step of the skill by its number, because the steps
   of the shared skill can have different numbers. A script in the helen checkout lists
   them:

   ```sh
   python3 helen/.agents/skills/move-skill-to-helen/scripts/step_refs.py --repo my-repo <skill>
   ```

5. Run your repository's checks.
6. Use the skill for a real task. Check that the agent follows the extension, and that
   the script uses your settings.

## Replace the other skills

Replace each skill in its own commit, so that a reviewer can compare the old text with
the new extension. Some skills tell the agent to use another skill; replace those
together. [Skills that work
together](../../book/src/skills.md#skills-that-work-together) lists them.

Keep a skill that only your repository needs. You can leave it in `.agents/skills/` or
move it to `.helen/skills/local/<name>/`. helen does not change skills in either place.

If several of your repositories have the same skill and helen does not have it, consider
moving it to helen; see [Adding a skill](../internals/adding-a-skill.md).

## Add rules, templates, hooks and workflows

Add each rule, template, hook, workflow and check in its own commit. Add workflows last,
because they can need a secret or a setting on GitHub. For each file:

1. Add it to `config.toml`. [The config folder](../../book/src/config.md#configtoml)
   shows which table it belongs in.
2. Run `compare`, and read the whole output. If your version does something that helen's
   does not, either find a setting that keeps it, or accept that you lose it and say so
   in the commit message.
3. Run `sync --seen` with the key from `compare`. If `compare` printed no key, run `sync`
   without `--seen`.
4. If your version has a different file name than helen's, `sync` does not replace it.
   Delete it, and the entry that runs it. For a hook, that entry is in
   `.claude/settings.json`.
5. Update the docs that `compare` listed, and do each step that `sync` printed as
   `left to do`.
6. Test it. For a template, open a pull request or an issue. For a hook, run a command
   that it should stop or warn about. For a workflow, start a run on GitHub. For a check,
   run it on a file with a problem that it should report, and then add it to your CI,
   because helen does not run it.

`actions sync` also changes the versions of the actions in your own workflows. To prevent
that, set `pins = false`; see [Versions of
actions](../../book/src/workflows.md#versions-of-actions).

## Tell your agents about the copies

Agents often correct a mistake in the file that they are reading. Add this to your
`AGENTS.md` or `CLAUDE.md`, so that they do not edit a copy:

```md
The skills in `.helen/skills/remote/` are copies from helen. Do not edit them, because
`helen.py check` fails on an edit. Write what is true only for this repository in
`.helen/skills/extensions/<name>.md`.
```

See also: [the guides](00-INDEX.md)
