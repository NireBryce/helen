---
name: task-report
description: Writes a report for evidence that has to outlive one chat turn, and deletes it once the task it belongs to is done.
when_to_use: A task gave results that are too long for the pull request body, such as an experiment table or an audit, or a finished task left a report behind.
---

# Keeping a task's evidence in a report

**Form:** procedure

## Applies to

Use this skill for results that a pull request would only sum up, and that would be
lost when the session ends: the table of an experiment, the findings of an audit, a
long comparison. Use it also for a long document that the user is asked to review.

Other material goes elsewhere:

- a rule or a fact that the task produced goes in the skill or the doc that owns it;
- a defect is an issue (skill `propose-issue`);
- the state of unfinished work is a handoff (skill `handoff`).

## Why this exists

A chat is lost when its session ends, and a pull request gives conclusions without the
evidence for them. A report keeps the evidence while the task is open. It is deleted
when the task is done, so that the repository does not collect old evidence, and the
history of git still has it.

## Before you start

`<repo>` is the checkout that holds the work. Read whichever of these exists, and
follow it where it differs from this file. `<top>` is what `git -C <repo> rev-parse
--show-toplevel` prints:

- `<top>/.helen/skills/extensions/task-report.md`
- `<top>/.agents/.helen/skills/extensions/task-report.md`

If neither exists, look in `AGENTS.md` or `CLAUDE.md` for a folder for working notes.
Without one, ask the user where the report goes. `<reports>` is that folder.

## Steps

1. **Decide whether it needs a report.** It does when the evidence is more than a short
   table or a paragraph, or when a later session needs it. Put anything shorter in the
   pull request.

2. **Write it** to `<reports>/YYYY-MM-DD-<topic>.md`:

   - Put a status line under the title: the date, what is left, the pull request, and
     when to delete the report.
   - Use the sections Question, Method, Results, Conclusions and Caveats. Put the
     criteria before the results, so that a reader can see that they were not chosen to
     fit the results.
   - Write for a reader who has no access to the chat. Use full dates, write "the user"
     and no name, and point at the file or command that holds a fact instead of copying
     its value.
   - In a public repository, leave out secrets, and what a security weakness lets
     somebody do.

3. **Ship it with the work**, on the same branch. Link it from the pull request:
   "Evidence: `<path>`, deleted when the task is done." If the task has several pull
   requests, say in the status line that the report stays until the last one has landed.

4. **Delete it when the task is done**, in your next change to the repository. First move
   each conclusion that has to last into the skill or the doc that owns it. A report is
   never the only place that holds a rule.

5. **Look for old reports** when the user asks, or during a sweep of the repository. Read
   the status line of each, and look up its pull request:

   ```sh
   gh api repos/<owner>/<name>/pulls/<number> --jq '.state, .merged'
   ```

   Delete those whose task is done.

## If something fails

- **A report names no pull request.** Find it with `git log -- <report>`, and correct the
  status line.
- **You cannot tell whether the task is done.** Keep the report, and ask the user.

_Version: 1_
_Last modified: 2026-12-27_
