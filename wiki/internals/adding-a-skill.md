# Adding a skill

_Last modified: 2026-12-31_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

Add a skill to helen when more than one repository would use it. This page lists the
files to create or change. [`AGENTS.md`](../../AGENTS.md) has the rules for the text of
a skill, under "What belongs in a shared skill" and "Writing a skill".
[Writing a skill](../../book/src/writing-a-skill.md) in the book says what a skill needs,
and what helen accepts into its catalog.

## Contents

- [Move a skill from another repository](#move-a-skill-from-another-repository)
- [Files to create or change](#files-to-create-or-change)
- [Add a plugin](#add-a-plugin)
- [Test the skill](#test-the-skill)

## Move a skill from another repository

To move a skill from another repository into helen:

1. In the repository that has the skill, list the names that must not be published. Add
   them to `.helen/config.toml`:

   ```toml
   [move-skill]
   private = ["myhost", "myaccount"]
   ```

2. Start an agent in a helen checkout, and ask it to move the skill. It follows
   [`move-skill-to-helen`](../../.agents/skills/move-skill-to-helen/SKILL.md). That
   skill separates the text into a shared skill and an extension, checks for private
   names, and tests the result.

Every skill is a folder in `.agents/skills/`. A plugin holds a link to each of its skills.
`move-skill-to-helen` belongs to no plugin, because it is useful only in helen. A new skill
of that kind also goes into `OWN` in `tests/test_skills.py`.

## Files to create or change

Create or change these files when you add a skill:

| File | What to do |
| --- | --- |
| `.agents/skills/<name>/SKILL.md` | write the skill. Its first step has to tell the agent to read the extension |
| `.agents/skills/<name>/scripts/` | add a [script](writing-a-script.md) for each step that is the same every time |
| `plugins/<plugin>/skills/<name>` | link to the skill, so that the plugin holds it: `ln -s ../../../.agents/skills/<name> plugins/<plugin>/skills/<name>`. Claude Code copies the skill into the installed plugin |
| the last lines of the `SKILL.md` | run `python3 scripts/stamp.py update`, which writes the version and the date |
| `tests/test_<script>.py` | test the script, including a case that it has to refuse |
| `book/src/skills.md` | add the skill to the table of its plugin. If its script has settings, add a table for them |

## Add a plugin

Each plugin is for one tool or one type of work, so that people install only the skills
that they use. To add a plugin:

1. Create `plugins/<plugin>/.claude-plugin/plugin.json`.
2. Add an entry to `.claude-plugin/marketplace.json`, with the same name and
   description.
3. Run `claude plugin validate .`, and `claude plugin validate plugins/<plugin>`. Both warn
   that there is no version. Do not add one: without it, Claude Code uses the commit as the
   version of the plugin, and each skill has a version of its own.
4. Add a section for the plugin to `book/src/skills.md`, and a row to the table in
   `README.md`.

## Test the skill

`tests/test_skills.py` checks the format of the skill, the link from the plugin,
and the entry of the plugin. `tests/test_docs.py` checks that the book lists the skill,
its scripts and its settings.

Neither test shows whether an agent finds the skill and follows it. To test that, run
`try_skill.py` from `move-skill-to-helen`. It starts an agent on a temporary repository.
The agent uses the user's account, so ask the user first.

See also: [the skills](../../book/src/skills.md) · [changing helen](00-INDEX.md)
