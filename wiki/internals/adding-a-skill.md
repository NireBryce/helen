# Adding a skill

_Last modified: 2026-12-26_

A skill comes to helen when more than one repository would use it. This page lists the files
that a new skill touches. The rules for its text are in [`AGENTS.md`](../../AGENTS.md), under
"What belongs in a shared skill" and "Writing a skill".

## Contents

- [A skill that a repository has already](#a-skill-that-a-repository-has-already)
- [The files](#the-files)
- [A new plugin](#a-new-plugin)
- [What the tests see](#what-the-tests-see)

## A skill that a repository has already

Start an agent in a helen checkout, and ask it to move the skill. It then follows
[`move-skill-to-helen`](../../.agents/skills/move-skill-to-helen/SKILL.md), which splits the
text into the shared part and that repository's extension, checks it for private names, and has
another agent try the result. That skill is only for work on helen, so it is in
`.agents/skills/` and in no plugin.

It needs a list of names that must not be published, in the `config.toml` of the repository that
the skill comes from:

```toml
[move-skill]
private = ["myhost", "myaccount"]
```

## The files

| File | What to do |
| --- | --- |
| `plugins/<plugin>/skills/<name>/SKILL.md` | write the skill. Its first step reads the extension |
| `plugins/<plugin>/skills/<name>/scripts/` | a step that is the same every time, [as a script](writing-a-script.md) |
| `.agents/skills/<name>` | a link to the skill, for a session that starts in helen: `ln -s ../../plugins/<plugin>/skills/<name> .agents/skills/<name>` |
| `tests/test_<script>.py` | the tests of the script, with a case that it has to refuse |
| `book/src/skills.md` | a row in the table of its plugin, and a table for its settings |

## A new plugin

A plugin is about one tool or one kind of work, so that a repository installs only what it
uses. It needs `plugins/<plugin>/.claude-plugin/plugin.json`, and an entry in
`.claude-plugin/marketplace.json` with the same name and description. `claude plugin validate`
checks both. Add a section to `book/src/skills.md`.

## What the tests see

`tests/test_skills.py` fails on a wrong frontmatter, a missing "Form" line or "Applies to"
section, a skill that does not name its extension, a missing link, and a plugin that the
marketplace does not list. `tests/test_docs.py` fails when the book lacks the skill, one of its
scripts or a setting.

They do not see whether an agent finds the skill and follows it. `try_skill.py`, in
`move-skill-to-helen`, starts an agent on a throwaway repository to show that. It uses the
user's account, so ask first.

See also: [the skills](../../book/src/skills.md) · [inside helen](00-INDEX.md)
