# Keeping a lessons page

_Last modified: 2026-12-28_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

A lessons page lists mistakes that were made in a repository, with a rule that prevents
each one. This guide explains the form of the page, how to set it up, and how to check it. The
skill [`record-a-lesson`](../../plugins/agent-workflow/skills/record-a-lesson/SKILL.md)
explains how to write an entry.

## Contents

- [Why keep one](#why-keep-one)
- [Decide what goes on the page](#decide-what-goes-on-the-page)
- [The form of the page](#the-form-of-the-page)
- [Set it up](#set-it-up)
- [Check it](#check-it)
- [Help agents find a lesson in time](#help-agents-find-a-lesson-in-time)
- [Change the form of a page](#change-the-form-of-a-page)

## Why keep one

An agent does not remember earlier sessions. Without a record, the next session repeats
a mistake that the last one already understood.

The lessons page also shows people why a rule in `AGENTS.md` exists.

## Decide what goes on the page

This table says where to write what you learned:

| What you learned | Where to write it |
| --- | --- |
| a mistake, or a surprising behavior of a tool | the lessons page, and its rule in the Home (see below) |
| how a part of the repository works | the doc about that part |
| the steps for a task that comes up again | a skill |
| a rule for every task | `AGENTS.md` |
| a bug that you do not fix now | an issue |

The **Home** of a lesson is the file that people and agents read while they do the work
that the lesson is about. Write the rule there, because few readers open the lessons page
first.

## The form of the page

Use the same form in every repository, so that agents and checks can read every page. A
lessons page is a list of numbered lessons, grouped by the moment at which each one applies:

```md
# Lessons learned

## Before you write a script

- **§2** Python and git end lines differently — Split text with `split("\n")`. Seen: 2026-01-07, a search missed text after a form feed. Home: `docs/scripts.md`. Enforced: `tests/test_search.py`.

## Before you merge

- **§1** [A pipe hides a failure](lessons-learned/1-a-pipe-hides-a-failure.md) — Use `set -o pipefail` when you pipe the output of a check. Seen: 2026-01-05, a failed test looked like a pass. Home: `AGENTS.md`, "Commands". Enforced: none.
```

| Part | What it is for |
| --- | --- |
| the group | readers need only the lessons for the work that they are about to do |
| the number | other files cite the lesson with it, so it never changes, even if the lesson moves to another group |
| the title and the rule | what to do or avoid |
| `Seen` | what happened, and when |
| `Home` | the file that states the rule for the people who need it |
| `Enforced` | the test, check or hook that catches the mistake, or "none" |
| an article, in a file of its own | the output, the commands and the explanation, if a few sentences are not enough |

The skill `record-a-lesson` explains each part.

A citation is the number with the sign `§`, such as `§2`. If you mean a lesson of another
repository, name the repository in words and link to its page.

## Set it up

To set up a lessons page:

1. Create the page, for example `wiki/lessons-learned.md`. Say at the top what it is for, and
   that the skill `record-a-lesson` adds to it.
2. Add the skill with `python3 .helen/helen.py add record-a-lesson`.
3. Write `.helen/skills/extensions/record-a-lesson.md`. Say where the page is, what to write
   for a lesson without a Home, and which checks to run.
4. Add a line to `AGENTS.md` that tells agents to record a lesson before they end a task,
   and names the skill.
5. Add the first lesson, as an example of the form.

## Check it

[factcheck](https://github.com/NireBryce/factcheck) can check a lessons page and the citations,
with this configuration in `.agents/factcheck`:

```toml
[plugins]
bundled = ["lessons-index", "lesson-refs"]

[lessons]
page = "wiki/lessons-learned.md"
articles = "optional"
check-home = true
fields = ["Seen", "Home", "Enforced"]
```

- `lessons-index` reports a missing number, an entry without one of its fields, an article
  that does not exist, and a Home that names a file or a skill that does not exist.
- `lesson-refs` reports a file that cites a number without an entry. It reads every file in
  the repository. List files with invented examples in `exclude` in `[lesson-refs]`.

If every lesson has an article, leave out `articles` and `fields`. Entries then need no `Seen`.

## Help agents find a lesson in time

Agents rarely read the whole lessons page. These measures help, the first one most:

1. **Prevent the mistake** with a test, a check or a hook.
2. **Put the rule in the Home**, in the step at which the mistake happens.
3. **Show a reminder** of one line when an agent edits a certain file or runs a certain
   command. In Claude Code, a hook can do this.

## Change the form of a page

If your lessons page has another form, such as a table, change it in a commit that adds no
lesson:

1. Search the repository for references to the page and to its headings.
2. Number the lessons in the order in which they were added. The oldest one gets `§1`.
3. Copy the text of each lesson into the parts of an entry, without rewording it. Put a long
   lesson into an article.
4. Write a short title for each lesson, and look for the test or check that enforces it.
5. Put each lesson into its group.
6. Correct the references that you found in step 1, the extension of `record-a-lesson`, and
   the settings of factcheck.
7. Compare the old page with the new one, to make sure that no text is lost. Then run the
   checks.

See also: [writing an extension](writing-an-extension.md) · [the guides](00-INDEX.md)
