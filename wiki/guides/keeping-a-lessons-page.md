# Keeping a lessons page

_Last modified: 2026-12-26_

A lessons page lists mistakes that were made in a repository, with a rule that prevents
each one. This guide explains how to set up such a page and which form to choose. The
skill [`record-a-lesson`](../../plugins/agent-workflow/skills/record-a-lesson/SKILL.md)
explains how to write an entry.

## Contents

- [Why keep one](#why-keep-one)
- [Decide what goes on the page](#decide-what-goes-on-the-page)
- [Choose a form](#choose-a-form)
- [Set it up](#set-it-up)
- [Help agents find a lesson in time](#help-agents-find-a-lesson-in-time)
- [Change the form later](#change-the-form-later)

## Why keep one

An agent does not remember earlier sessions. Without a record, the next session repeats
a mistake that the last one already understood.

The page is also useful to people. It shows why a rule in `AGENTS.md` exists, and
whether it is still needed.

## Decide what goes on the page

| What you learned | Where to write it |
| --- | --- |
| a mistake, or a surprising behavior of a tool | the lessons page, and its rule in the Home |
| how a part of the repository works | the doc about that part |
| the steps for a task that comes up again | a skill |
| a rule for every task | `AGENTS.md` |
| a bug that you do not fix now | an issue |

The **Home** of a lesson is the file that people and agents read while they do the kind
of work that the lesson is about. The rule has to be there, because few readers open the
lessons page first.

## Choose a form

| Form | Choose it if | Its cost |
| --- | --- | --- |
| a table with a row for each lesson | most lessons fit into two sentences. Start with this one if you are not sure | long rows are hard to read, and there is no space for a command with its output |
| a section for each lesson | most lessons are about tools, and the reader needs the error message and a command | the page gets long, and similar lessons are hard to compare |
| a numbered index, with an article for each lesson | there are dozens of lessons, and skills or comments refer to them | each lesson has two or three places to update, and the numbers can never change |

Use one form for the whole page. Agents copy the form of the entries that they see.

## Set it up

1. Create the page, for example `wiki/lessons-learned.md`. Say at the top what it is
   for, and that the skill `record-a-lesson` adds to it.
2. Add the skill with `python3 .helen/helen.py add record-a-lesson`.
3. Write `.helen/skills/extensions/record-a-lesson.md`. Say where the page is, which
   form it has, which words it uses for a lesson without a Home, and which checks to
   run.
4. Add a line to `AGENTS.md` that tells agents to record a lesson before they end a
   task, and names the skill.
5. Add the first lesson. An example shows the form better than a description.

If you use [factcheck](https://github.com/NireBryce/factcheck), its plugin
`lessons-index` can check the page. For a table, it reports a row without a Home, and a
Home that does not exist. For a numbered index, it reports a number without an entry or
an article. This is the configuration for a table:

```toml
[plugins]
bundled = ["lessons-index"]

[lessons]
page = "wiki/lessons-learned.md"
shape = "table"
columns = ["What happened", "Rule", "Home"]
```

## Help agents find a lesson in time

Agents rarely read the whole page. These measures help, and the first one works best:

1. **Prevent the mistake** with a test, a check or a hook. Then nobody has to know the
   lesson.
2. **Put the rule in the Home**, in the step at which the mistake happens.
3. **Show a reminder** when an agent edits a certain file or runs a certain command. In
   Claude Code, a hook can do this. Keep the reminder to one line, and show it once in a
   session.
4. **Sort the page by the moment at which a lesson applies**, such as "Before you
   merge". A reader then needs only one group.

## Change the form later

Change the form in a commit of its own that adds no lesson, so that a reviewer can
compare the old text with the new. If other files refer to the entries, search for those
references first. Update the extension in the same commit.

See also: [writing an extension](writing-an-extension.md) · [the guides](00-INDEX.md)
