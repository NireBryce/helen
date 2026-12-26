# Lessons learned

_Last modified: 2026-12-26_

This page lists mistakes that were made in helen, with a rule that prevents each one.
The column "Home" names the file that contains the rule. Read the list before you change
a script that searches, merges or deletes.

## Contents

- [Lessons](#lessons)
- [Add a lesson](#add-a-lesson)

## Lessons

| What happened | Rule | Home |
| --- | --- | --- |
| 2026-12-24: `sync` replaced a link in `.agents/skills/` that it had not created (a4f532d). | Replace or remove a link only if it points into the config folder. Refuse if anything else is at the path. | `scripts/helen.py` |
| 2026-12-24: `find_records.py` reported "nothing matched" after a search that a shallow clone or a result limit had cut short (333c637). | Use different exit statuses for "found nothing" and "could not search everything". | `wiki/internals/writing-a-script.md` |
| 2026-12-25: `check` passed although Claude Code could not find the skills, because `.claude/skills` was a folder instead of a link (cfca5f9). | Check that Claude Code can reach each skill through `.claude/skills`. | `scripts/helen.py` |
| 2026-12-25: `worktree.py prune` used `gh pr list`. Cloud sessions refuse that command, so `prune` found no merged pull requests there (ce7d59f, 7ce15fc). | Use `gh api` for every request to GitHub. | `wiki/internals/writing-a-script.md` |
| 2026-12-25: `ship.py` merged a pull request by rebase while another open pull request contained the same commits. The second one then had conflicts (cde10a5). | Use a merge commit if another open pull request contains the commits. | `plugins/agent-workflow/skills/ship/SKILL.md` |
| 2026-12-25: `ship.py land` used the date of a review to detect changes. GitHub does not give an edited review a new date (68546cc). | Compare the text of a review to find out whether it changed. | `wiki/internals/writing-a-script.md` |
| 2026-12-25: `ship.py` passed a long description as an argument. The command failed after the branch was already pushed (b713fb6). | Pass long text in a file or on standard input. | `wiki/internals/writing-a-script.md` |
| 2026-12-25: `find_change.py` missed text after a form feed, because Python's `splitlines()` splits lines there and git does not (dc9af42). | Split text with `split("\n")`. | `wiki/internals/writing-a-script.md` |
| 2026-12-25: `concepts.py suggest` missed commits from the first day of its range, because git added the current time to the date (7b4333f). | Add a time to each date that you pass to git. | `wiki/internals/writing-a-script.md` |
| 2026-12-25: a test of `ship.py ready` had a time limit of 0.6 seconds, and failed on a slow CI runner (31525ab). | Give a test that expects success a long time limit. | `tests/test_ship.py` |
| 2026-12-25: after a skill moved to helen, other files still named its old step numbers, which now belonged to different steps (d7b4c7b). | Keep the number of a step once another file cites it, and search for citations when you move a skill. | `AGENTS.md`; `.agents/skills/move-skill-to-helen/SKILL.md` |
| 2026-12-26: the README said that `helen.py --help` describes the format of a source file. The command prints only the first paragraph of that description (59f6748). | Run a command before you write what it does. | `wiki/meta/styleguide.md` |
| 2026-12-26: the first version of the book and the wiki was committed without a read-through for "Writing plainly", and had to be rewritten. | Follow the skill `plain-prose` before you commit text that you wrote. | `AGENTS.md`; `plugins/docs-hygiene/skills/plain-prose/SKILL.md` |

## Add a lesson

Add a lesson when somebody committed a mistake that a rule would have prevented.

1. Write the rule in the file that people read for that type of work: `AGENTS.md`, a
   skill, a wiki page, or the text at the top of a script.
2. Add a row at the end of the table. Give the date, describe the mistake in one or two
   sentences, and name the commit that corrected it.
3. Run `factcheck check`. It fails if "Home" is empty or names a file that does not
   exist.

Do not add lessons from other repositories.

See also: [design-notes.md](design-notes.md) · [known-limits.md](known-limits.md) ·
[changing helen](00-INDEX.md)
