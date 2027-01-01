# When helen refuses

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

helen refuses a command that could lose your work, and then changes no files. `check`
prints one line for each problem. This page lists the messages. `…` stands for a part
that varies, such as a file name.

## About the skills

helen prints these messages about skills:

| Message | Cause | What to do |
| --- | --- | --- |
| `needs exactly one of` | there is no `config.toml`, or both `.helen/` and `.agents/.helen/` have one | write one, or delete one of the two |
| `so there is nothing to copy` | each table of the repository has `source = "here"`, and it takes nothing from helen | run the commands that the message names |
| `this is a checkout of helen` | `add` would copy a skill of helen into helen | edit the skill in `.agents/skills/`, or name another repository with `--repo` |
| `no lock.json; run sync` | nobody has run `sync` in this repository | run `sync` from a helen checkout |
| `refusing to overwrite:` | somebody edited a file that `sync` wrote | run `git diff` to read the edit. To keep it, move it to an extension, a setting or [helen](../../wiki/guides/changing-a-shared-file.md). Then run `sync --force` |
| `refusing to replace what can be newer:` | `sync` would write an older version, or `add` would replace a skill of yours that is not older than helen's | compare the two. Put what helen lacks in an extension or in [helen](../../wiki/guides/changing-a-shared-file.md), then use `--force`. See [Versions](how-it-works.md#versions) |
| `edited: …` | somebody edited a file that `sync` wrote | do the same as for `refusing to overwrite:` |
| `missing: …` | somebody deleted a file that `sync` wrote | run `sync --force`, which writes it again |
| `not from helen: …` | there is a file in `skills/remote/` or `skills/compiled/` that `sync` did not write | move it out of the folder if you need it. `sync --force` deletes the ones in `skills/remote/`. Delete one in `skills/compiled/` by hand |
| `already there and not made by sync:` | your repository has a skill with the same name | run `add <skill>` to replace it. To keep it, move it to `skills/local/` and rename it |
| `both shared and local: …` | the skill is in the list `skills` and also in `skills/local/` | delete one of the two |
| `helen has no skill named …` | the name is wrong, or helen got the skill after the commit in your lock file | check the name in [The skills](skills.md), then run `sync --update` |
| `extension of no listed skill: …` | there is an extension for a skill that is not in the list `skills` | add the skill to the list, or rename or delete the extension |
| `Claude Code does not see …` | `.claude/skills` is a folder instead of a link, so Claude Code does not find the skills in `.agents/skills/` | delete each skill in that folder that a shared skill of the same name replaces. Move the others to `skills/local/`, delete the folder, and run `sync` |
| `synced from uncommitted edits; …` | you ran `sync --from` with a helen checkout that had uncommitted changes | merge the changes into helen, then run `sync --update` |
| `not synced: …` | `sync --all` updated the other kinds of files, and these refused | read the message above it, under the name of the kind |
| `refusing to remove …` | `add` would delete a file with uncommitted changes | commit the file. If the changes are not yours, ask their author first |
| `cannot edit \`skills\` in …` | `add` cannot change the list `skills` without changing other parts of `config.toml` | add the name yourself, then run `sync` |

## About workflows, templates, hooks, rules and checks

helen prints these messages about workflows, templates, hooks, rules and checks:

| Message | Cause | What to do |
| --- | --- | --- |
| `this changes what this repository has: …` | `sync` would change a file that helen did not write | run `compare`, read the output, and run `sync --seen` with its key |
| `refusing to replace …`, `refusing to change …` | the file has uncommitted changes, or was never committed | commit it |
| `refusing to replace what is newer:` | the source has an older version of helen than the one that wrote the files | update the checkout or `ref` that you copy from. To go back on purpose, run `<kind> sync --force` |
| `… was never synced; …` | the table is in `config.toml`, and nobody has run `sync` for it | run the `sync` command in the message |
| `… changed since the last sync; …` | somebody changed the table in `config.toml` after the last `sync` | run the `sync` command in the message |
| `changed since the last sync: the source of …` | with `source = "here"`, somebody changed a file in `managed-files/` and did not install it again | run the `sync` command in the message |
| `takes only` | a key in the table does not exist | compare it with the keys in the message |
| `is for a … that is not listed` | `config.toml` has a table with the settings of a file, and the file is not in the list | add the file to the list, or delete its table |
| `has to set` | a required setting is missing | set it |
| `cannot be used here` | the value contains a character that has a special meaning in YAML or in a shell | choose a value with letters, digits, spaces and `. : / , * _ + -` |
| `belongs to another owner, who could change what runs here` | `source` is a repository of a different owner | read the files that you would copy, then add the repository to `trusted` |
| `is not pinned to a commit` | an action in a workflow has a tag or a branch as its version | replace it with a full commit; see [Versions of actions](workflows.md#versions-of-actions) |
| `Dependabot changes the versions of actions too` | helen and Dependabot would change the same lines | see [Versions of actions](workflows.md#versions-of-actions) |
| `… does not run on …, by …` | the settings of Claude Code have no entry for the hook | run `hooks sync` |
| `… turns every hook off, with \`disableAllHooks\`` | somebody set `disableAllHooks` to `true` in the settings of Claude Code | take it out of the file in the message, if the hooks should run |
| `is gone from config.toml, and what it wrote is still here` | somebody deleted a table before `sync` deleted its files | add the table again with an empty list, and run `sync` for it |

## About portals

`helen.py portals` prints these messages:

| Message | Cause | What to do |
| --- | --- | --- |
| `carried: …` | helen changed a rule that you added a paragraph to, and `sync` put helen's new text into your local portal | this is no error. Read the file, and commit it |
| `it had the text that helen's had before` | your local portal had helen's old text, and helen's text changed | this is no error. Commit the change |
| `REVIEW …` | your text and helen's differ, and helen cannot tell which one should stay | this is no error. Settle it with [`portals decide`](portals.md#when-your-text-and-helens-differ) |
| `portal …: edit …` | somebody edited the portal in `AGENTS.md` | make the change in the file that the message names. Then run `portals sync --force`, which replaces the edit |
| `the edit is outside every portal` | somebody added text to `AGENTS.md` between or after the portals | put the text in a local portal |
| `changed since the last sync: portal …` | somebody changed, added or deleted a local portal, or a shared one in the repository that has it | run `portals sync` |
| `there is no portal named …` | the list `agents` has a name that neither helen nor `portals/local/` has | correct the name, or write the local portal |
| `is in no file: list …` | there is a local portal that no list has, so its text would be missing | add it to `agents` or `after`, or delete it |
| `helen's portal has no rule …` | `drop` or `after` names a rule that helen does not have, or does not have any more | choose one of the rules in the message |
| `helen renamed it to …` | a rule that you replace, drop or add text behind has a new name, and the same text | do what the message says: rename your local file, or change the name in `config.toml` |
| `Its new name can be …` | the rule is gone, and a new rule has a text that is close to the old one | read both texts. If it is the same rule, use the new name |
| `replaces the whole portal, so it cannot have changes to its rules too` | there is a local file for the portal and also a change to one of its rules | delete one of the two |
| `CLAUDE.md is not the same file as AGENTS.md` | both files exist, and neither is a link to the other | put all the text in `AGENTS.md`, and make `CLAUDE.md` a link to it |
| `line …: portal …` | the markers in the file are wrong, for example because one has no end | correct the markers. The [specification](https://github.com/NireBryce/text-portal/blob/main/SPEC.md) has the rules |
| `changed since the last sync: skill …` | the extension of a compiled skill changed, or `sync` brought a newer skill | run `portals sync` |
| `so sync does not touch it` | a folder in `skills/compiled/` is a link, or a file is where a folder belongs, or the other way round | remove it, and run `portals sync` again |
| `cannot be compiled, because the end of the skill would be inside its text` | the extension has a block of code without an end, a block of code that opens on the line of a list marker (`- ` and then the fence), or a marker of a portal | close the block, open it on a line of its own, or take out the marker. Then run `portals sync` |
| `does not mark the step that reads the extension` | helen cannot compile this skill yet | take the skill out of `skills` in `[portals]`. The agent then reads the extension |
| `has no extension and no changed step here` | the list `skills` in `[portals]` has a skill that you add nothing to | this is no error. Take the skill out of the list, or write the extension |
| `the steps of … changed in helen` | a newer version of the skill moved, removed or renamed a step that you change | rename your file, or change the number in `[portals.skill-steps.<skill>]`, then run `portals sync --renamed` with the options of the run that said so. If that says nothing moved, leave `--renamed` out |
| `helen moved rules to other names` | a name of a rule that you replace or drop now has another text, and yours is under the name in the message | rename your file, or the entry in `[portals.<portal>]`, then run `portals sync --renamed` with the options of the run that said so. If that says nothing moved, leave `--renamed` out |
| `so it cannot be changed` | the skill has no step with that number, or two lists with it | use the number of a step that the skill has once |
| `is from a newer helen, whose format of portals this one does not know` | your copy of `helen.py` is older than the lock file | run `sync --update` |
| `is the same as helen's text now` | helen has the text of your local portal | delete your file, and run `portals sync` |
| `there is no open finding about …` | the name is wrong, or somebody has decided it | run `portals check` to see the open ones |

## Other messages

The tables above do not contain these messages:

- **`git … failed:` with `reference is not a tree`.** The lock file names a commit that
  helen's repository does not have. The cause is usually `sync --from` with a commit
  that was never pushed. Push the commit, or run `sync --update`.
- **`invalid choice` or `unrecognized arguments`.** Your copy of `helen.py` is older than
  the command or the option, or you misspelled it. Run `sync --update` to get the newest
  copy.
- **`this file is not in a helen checkout` from a `list` command.** `list` works only in a
  helen checkout.
- **`this helen has no …/` from another command.** The commit in the lock file is older
  than that kind of file. Use `--update`. When you see it with `--update` too, your copy of `helen.py`
  is older than 0.3.0, which moved these files to `managed-files/`. Run
  `sync --all --update`, which gets the newest copy first.
