---
name: record-a-lesson
description: Adds a mistake or a surprise from the current task to the repository's page of lessons, with a rule that prevents it.
when_to_use: A tool behaved unlike you expected, a check passed while the thing it tests was broken, a workaround took more than one try, or a mistake reached a commit, CI or the user. Before ending that task, without being asked. Also when asked to write down a lesson.
---

# Recording a lesson

**Form:** procedure

## Applies to

Use this skill before you end a task in which one of these happened:

- a tool, a library or a service behaved differently from what you expected, and that
  cost you a try or made a check misleading;
- a test or a check passed while the thing that it tests was broken;
- you needed a workaround to get something to run;
- you made a mistake that reached a commit, CI or the user, and a rule would have
  prevented it.

If the repository has a page of lessons, add the lesson without being asked. If it has
none, ask the user whether to create one.

Do not use it for:

- a bug in the repository's own code. Fix it, or use skill `propose-issue`. You can
  still record the general rule that the bug taught;
- something that a doc, a skill or an existing lesson already says. Make that text
  clearer instead;
- a fact about how the repository works. That belongs in its docs (skill `docs-sync`).

## Why this exists

An agent starts each session without a memory of the last one, so it repeats a mistake
that nobody wrote down. A lesson that is only on the page of lessons does not help much
either, because an agent rarely reads that page before it makes the mistake. So each
lesson has two parts: an entry on the page, and a rule in a file that an agent reads
while it does that kind of work.

## Before you start

- `<repo>` is the checkout that has the page. Read whichever of these files exists, and
  follow it where it differs from this one. `<top>` is what
  `git -C <repo> rev-parse --show-toplevel` prints:

  - `<top>/.helen/skills/extensions/record-a-lesson.md`
  - `<top>/.agents/.helen/skills/extensions/record-a-lesson.md`

- Find the page of lessons. Without an extension, look in `AGENTS.md` or `CLAUDE.md`,
  and search the file names for `lessons`. Read the start of the page and two entries:
  they show the form, and the page often says how to add one.
- Make the change in the worktree and on the branch of your task.

## Steps

1. **Search for the lesson.** Search the page, the skills and `AGENTS.md` for the error
   message and for the name of the tool. If the lesson is there, make it clearer or add
   your case to it, and go to step 6.

2. **Write the rule**: what to do or avoid, in a sentence that starts with a verb. Leave
   out what is special about your task, so that the rule applies the next time. "Read
   the exit status before you merge" is a rule. "PR 12 was merged too early" is only
   what happened.

3. **Put the rule in its Home.** The Home is the file that an agent reads while it does
   this kind of work:

   | The rule applies to | Home |
   | --- | --- |
   | one kind of task | the skill for that task |
   | one script or module | the comment at its top |
   | one area of the repository | the doc or the rule file about that area |
   | every task | `AGENTS.md`. Propose the text to the user, because every session reads that file |

   If a test, a check or a hook can prevent the mistake, add that, or suggest it to the
   user. It works even if nobody reads the rule.

   If there is no fitting Home, say so in the entry.

4. **Write the entry**, in the form that the page has. "How to write an entry" describes
   the three usual forms.

5. **Update what belongs to the page**: its table of contents, its date, and any map or
   index that lists the lessons.

6. **Read your text through** with skill `plain-prose`. Then run the repository's checks
   on its docs.

7. **Commit it** with the other changes of your task. If there are none, use a commit of
   type `docs`. Tell the user which lesson you recorded and where its Home is.

## How to write an entry

These rules apply to every form:

- Say what happened in one or two sentences, with the date. Use the words of the error
  message, because the next agent searches for them.
- Say how you know. If you did not test something, say that (skill `fact-hygiene`).
- Leave out the story of your session. The commits and the issue have it.
- If the repository is public, leave out names of machines and accounts. If a guard
  failed, say only what it enforces now, because a description of what it missed helps
  an attacker.

### A table

Each lesson is one row. This form suits short lessons that need no proof.

```md
| What happened | Rule | Home |
| --- | --- | --- |
| 2026-01-05: `make test \| tail` exited with 0 although a test failed. | Use `set -o pipefail` when you pipe the output of a check. | `AGENTS.md`, "Commands" |
```

Use the columns that the page has. Each row needs a Home, or the words that the page
uses for "none".

### One section for each lesson

This form suits lessons about a tool, where the reader needs the message and a command.
Give each section these parts:

1. The error or the surprising output, copied into a code block.
2. The rule. Start with the general fact about the tool, and use your case as the
   evidence.
3. A command or an example that shows it. Run it before you write it down.
4. How you checked it, with the date and the version of the tool.

The heading names the topic, such as "Running the linter without a network".

### A numbered index with an article for each lesson

This form suits a repository with many lessons that other files refer to by number.

1. Take the next free number. Never change the number of an old lesson, because other
   files refer to it.
2. Write the article in a file of its own. Say what was assumed, what was true, how it
   was found and what to do instead.
3. Add one line to the index, in the group for the moment at which the lesson applies,
   such as "Before you say that a change works". The line has the rule, the Home, and
   what enforces the rule. If only text does, write "none": that shows where a check is
   missing.
4. Write the number in the Home too, so that somebody who edits the rule can find the
   reason for it.

## Changing and removing a lesson

- If a lesson is wrong, correct it. Do not add a second one that says something else.
- If a check or a change in the tool now prevents the mistake, say so in the entry.
  Remove the entry only if the same mistake cannot happen somewhere else.
- If several sessions made the same mistake although the rule was written down, the rule
  is not enough. Suggest a test, a check or a hook.

## If something fails

- **You cannot reproduce what happened.** Write the entry with "likely" and say what you
  did not test, or leave it out if it is only a guess.
- **A check says that a Home does not exist.** The file was renamed. Correct the entry.
- **The page is too long to read.** Do not shorten entries in the same change. Suggest
  another form to the user; helen's guide describes [how to choose one and how to change
  it](https://github.com/NireBryce/helen/blob/main/wiki/guides/keeping-a-lessons-page.md).
