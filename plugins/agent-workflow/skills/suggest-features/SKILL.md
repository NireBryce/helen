---
name: suggest-features
description: Suggests features for the tools that a task used, when a missing one cost the agent steps that every later session repeats.
when_to_use: At the end of a task in which a tool, a script, a check or a skill made you write a workaround, copy logic, or repeat a step by hand. Also when asked which features you would request.
---

# Suggesting features that agents need

**Form:** procedure

## Applies to

Use this skill at the end of a task, when a missing feature cost you steps that a later
session will repeat, or when the user asks what you would request. For example:

- You wrote a workaround for a missing option or function.
- You copied logic that the tool already has, because you could not call it.
- You did several steps by hand that the tool could do in one.
- The output of a tool left out what you needed, so you had to guess.

Do not use it for:

- something that fails or reports what is false. That is a bug: use skill `propose-issue`;
- a change that would save nobody a step. Mention it in your report, or leave it out.

## Why this exists

An agent works around a missing feature and moves on, and the next session works around it
again. The user does not see these extra steps unless the agent reports them.

## Before you start

Finish the task first. `<repo>` is the checkout that you are working in. Read whichever of
these files exists, and follow it where it differs from this one. `<top>` is what `git -C
<repo> rev-parse --show-toplevel` prints:

- `<top>/.helen/skills/extensions/suggest-features.md`
- `<top>/.agents/.helen/skills/extensions/suggest-features.md`

## Steps

1. **Choose what to suggest.** For each suggestion, name the step that you had to take
   because the feature was missing, and the file or the command. If you cannot name one, drop
   the suggestion.

2. **Check that the feature does not exist.** Read `--help`, the docs or the source of the
   version that is current now, which can be newer than the one that you used.

3. **Write the suggestions in your report**, under "Feature requests", with one line for each:
   what you had to do, and then the feature.

   Stop here if the user did not ask for issues, and the extension does not either.

4. **Check where an issue may go.** For each repository, run:

   ```sh
   gh api repos/<owner>/<name> --jq '{owner: .owner.login, fork: .fork, issues: .has_issues}'
   ```

   File only if `owner` is the owner of `<repo>`, `fork` is `false`, and `issues` is `true`. A
   fork contains the code of another project, and its feature requests belong there. For any
   other project, offer the user a draft that they can file.

5. **Draft and file the issue with skill `propose-issue`**, from its step 3 on: search for an
   existing issue, write the draft, run the check, and ask the user. Use the label
   `enhancement` if the repository has it. In the draft, "Problem" says what the agent had to
   do without the feature. "Proposal" starts with how somebody would use it, such as the option
   or the setting, and shows an example.

   Its scripts need a checkout of the repository that gets the issue. If you have none, clone
   it into a temporary folder.

   If a closed issue asked for the same feature, read why it was closed before you ask again.

6. **Add the link to each issue** to its line in the report.

## How many

File at most three issues for one task, because the owner has to read each one. Choose the
ones that save the most steps, and leave the others in the report.

## If something fails

- **A repository does not pass step 4.** Leave the suggestion in the report, and offer a draft.
- **`gh api` answers 404 or 403.** You cannot see the repository, or this session has no access
  to it. Tell the user, and do not file the issue in another place.

_Version: 1_
_Last modified: 2026-12-27_
