# Merging a contribution with credit

_Last modified: 2026-12-29_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This guide explains how to merge somebody else's pull request, with your own fixes added, so
that they stay the author of their work. It is for a maintainer who decides how to do that.
The skill
[`handling-contributions`](../../plugins/agent-workflow/skills/handling-contributions/SKILL.md)
has the steps and the commands, also for reading the code safely before you run it.

## Contents

- [Decide who makes a change](#decide-who-makes-a-change)
- [How each way of merging treats the author](#how-each-way-of-merging-treats-the-author)
- [Add your fixes to their pull request](#add-your-fixes-to-their-pull-request)
- [When you cannot push to their branch](#when-you-cannot-push-to-their-branch)
- [Check the credit](#check-the-credit)

## Decide who makes a change

When a pull request needs another change, make the change yourself if you can. A request costs
the contributor time, and the pull request waits for their answer. Request a change when only
the contributor can make it, for example because they have the system on which a problem
occurs.

An agent does not make this decision. It lists the changes, and asks you who makes each one,
before it posts a review or a comment.

## How each way of merging treats the author

A merge commit is the way that changes nothing in the contributor's commits. This table
compares it with the others:

| Way | The contributor's commits | Author in the history |
| --- | --- | --- |
| Merge commit | unchanged, with the same ids | the contributor for theirs, and you for yours |
| Rebase and merge | written again, with new ids | the contributor for theirs, and you for yours |
| Squash and merge | combined with yours into one new commit | shared by one commit, so it no longer shows who wrote what |
| Copy the change into your own commit | not used | you, unless you add a `Co-authored-by:` line |

After a copy, their pull request is closed and not merged. The other three mark it as merged.

## Add your fixes to their pull request

Put your fixes in new commits on top of theirs, and push them to the branch of their pull
request. The pull request then has their commits and yours, each with its own author, and a
merge commit keeps it so.

You can push to a branch in a contributor's fork while "Allow edits from maintainers" is on
for the pull request. Push without force, because a forced push can remove their commits.

CI may wait for your approval, also after your own push. On 2026-12-29, GitHub held the runs of
two pull requests from a fork after a maintainer had pushed to them. Read all of the code
before you approve a run.

## When you cannot push to their branch

If "Allow edits from maintainers" is off, start a branch of your own at the last commit of
their pull request, add your fixes, and open a pull request from it. Land it with a merge
commit. GitHub's documentation says that a pull request is marked as merged when its commits
reach the base branch in another way, so theirs is marked too.

## Check the credit

After the merge, look at the commits of the pull request on GitHub. Each one shows the account
of its author. A commit without an account has an email address that GitHub does not know. The
contributor can add that address to their account.

See also: [guides](00-INDEX.md) · [contributing to helen](../../CONTRIBUTING.md)
