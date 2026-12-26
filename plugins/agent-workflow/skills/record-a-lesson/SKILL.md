---
name: record-a-lesson
description: Records what a session learned from a mistake or a surprise on the repository's page of lessons, with the rule that prevents it.
when_to_use: A check passed although the thing it checks was broken, a tool behaved unlike you expected, a workaround took more than one try, or somebody committed a mistake that a rule would have prevented. Before ending the task, without being asked.
---

# Recording a lesson

**Form:** procedure

## Applies to

Use this skill before you end a task in which one of these happened:

- A test or a check passed although the thing that it tests was broken.
- A tool, a library or a service behaved differently from what you expected, and that cost
  you a try or gave you a wrong result.
- You needed more than one try to find a workaround.
- Somebody committed a mistake that a rule would have prevented.

Do it without being asked.

Do not use it for a bug in the repository's own code. Correct the bug, or use skill
`propose-issue`. If the bug also taught something that holds for other code, record only
that part.

## Why this exists

A new session does not remember the last one. A mistake that nobody writes down is made
again, and a page that only tells what happened does not prevent it either, because agents
read the rules for a task and not the history of every mistake. Each lesson therefore
needs a rule, in a place that people read at the moment when it applies.

## Before you start

`<repo>` is the checkout that you are working in. Read whichever of these files exists, and
follow it where it differs from this one. `<top>` is what `git -C <repo> rev-parse
--show-toplevel` prints:

- `<top>/.helen/skills/extensions/record-a-lesson.md`
- `<top>/.agents/.helen/skills/extensions/record-a-lesson.md`

The extension names the page of lessons and says what an entry looks like. Without an
extension, look for the page:

```sh
git -C <repo> ls-files | grep -i lesson
```

Give a new entry the shape of the ones on that page. If there is no such page, ask the user
where to keep lessons.

## Steps

1. **Search for the lesson.** Look on the page, in `AGENTS.md` or `CLAUDE.md`, and in the
   skills, for the error message and for the name of the tool. If the lesson is there, and
   you made the mistake all the same, improve that text: say it earlier, or use the words
   that you searched for. Do not add a second entry.

2. **Write what happened in one or two sentences**, with the words that somebody would search
   for. Copy an error message exactly. Give the date and the commit that corrected the
   mistake, when there is one.

3. **Write the rule**: what to do, or what to avoid. Write the general rule first. What
   happened in this repository is the evidence for it.

4. **Choose the home of the rule.** That is the file that somebody reads before they do this
   kind of work: a skill, a section of `AGENTS.md`, a page of the docs, or the comment at the
   top of a script. Take the first that fits:

   | The mistake | Home |
   | --- | --- |
   | a check could have found it | a test, a lint rule or a hook that fails, with a case that it has to catch |
   | belongs to one kind of task | the skill or the page for that task |
   | belongs to one file | a comment in that file |
   | any session can make it, in any task | `AGENTS.md`. Propose this to the user first, because every session reads that file |

   Write the rule there in the same change. If you cannot, write "none yet" as the home, and
   tell the user.

5. **Show that it is true.** Run a command that shows the behavior, and give the version of
   the tool and the date (skill `fact-hygiene`). If you did not run something, say so.

6. **Add the entry to the page**, with a link to the home of the rule. If the page numbers
   its lessons, use the next number, and never change an old one, because other files cite it.

7. **Run the checks of the repository on its docs**, and commit the lesson with the change
   that taught it. If the task changed nothing else, commit it alone.

## What to leave out

- The story of the session: what you tried first, and how long it took. The commit and the
  issue have that.
- What holds only for the bug that you corrected.
- In a public repository: names of machines, people and accounts, and how a guard or a
  check was passed. Write what it enforces now.

## If something fails

- **You cannot say what the rule is.** Then it is not a lesson yet. If the cause is unknown,
  use skill `investigate-bug`, or tell the user what you saw.
- **The page is too long to search.** Skill `trim-docs` shortens it. Do not start a second
  page.
