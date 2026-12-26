# Lessons learned

_Last modified: 2026-12-26_

This page lists mistakes that were made in helen, and the rule that each one led to. The rule
itself is in the file under "Home", where somebody who does that work reads it. Read this page
before you change a script that searches, merges or deletes.

## Contents

- [Lessons](#lessons)
- [Add a lesson](#add-a-lesson)

## Lessons

| What happened | Rule | Home |
| --- | --- | --- |
| 2026-12-24: `sync` replaced a link in `.agents/skills/` that it had not made (a4f532d). | Replace or remove a link only when it leads into the config folder, and refuse any other path that is taken. | `scripts/helen.py` |
| 2026-12-24: `find_records.py` said that nothing matched when a shallow clone or a limit had hidden a part (333c637). | Give "found nothing" and "could not look everywhere" different answers and exit statuses. | `wiki/internals/writing-a-script.md` |
| 2026-12-25: `check` passed while Claude Code did not find the synced skills, because `.claude/skills` was a folder of its own (cfca5f9). | Check what the agent's harness reads, and not only what was written. | `scripts/helen.py` |
| 2026-12-25: `worktree.py prune` used `gh pr list`, which cloud sessions refuse, so no merged pull request counted there (ce7d59f, 7ce15fc). | Use `gh api`, and no other `gh` command. | `wiki/internals/writing-a-script.md` |
| 2026-12-25: `ship.py` landed a pull request by rebase while another one had its commits, and left that one in conflict (cde10a5). | Land by a merge commit when another open pull request is based on the branch or has its commits. | `plugins/agent-workflow/skills/ship/SKILL.md` |
| 2026-12-25: `ship.py land` compared comments by their date, and an edited review has no new one (68546cc). | Compare the text of what was read, and not its date. | `wiki/internals/writing-a-script.md` |
| 2026-12-25: `ship.py` passed a long description as an argument, and stopped after it had pushed the branch (b713fb6). | Pass a long text in a file or on standard input, because an argument has a limit in bytes. | `wiki/internals/writing-a-script.md` |
| 2026-12-25: `find_change.py` missed text after a form feed, because Python ends a line there and git does not (dc9af42). | Split text at newlines only. | `wiki/internals/writing-a-script.md` |
| 2026-12-25: `concepts.py suggest` left out a part of a day, because git adds the present time to a date (7b4333f). | Give git a time with a date. | `wiki/internals/writing-a-script.md` |
| 2026-12-25: a test gave `ship.py ready` less than a second, and failed on a slow CI runner (31525ab). | A test that waits for success gets a long limit, and ends as soon as the result is there. | `tests/test_ship.py` |
| 2026-12-25: citations of a skill's steps by number named the wrong step after the skill had moved (d7b4c7b). | Keep the number of a step once something cites it, and look for citations when a skill moves. | `AGENTS.md`; `.agents/skills/move-skill-to-helen/SKILL.md` |
| 2026-12-26: the README said that `helen.py --help` explains the format of a source file. It prints only the first paragraph of the description. | Run a command before you write that it does something, `--help` included. | `wiki/meta/styleguide.md` |

## Add a lesson

Add a row when a mistake was committed, and a rule would have prevented it.

1. Write the rule where somebody reads it while doing that work: `AGENTS.md`, a skill, a wiki
   page, or the description of a script.
2. Add the row at the end, with the date, one sentence, and the commit that corrected it.
3. Run factcheck. It fails a row whose Home is empty or does not exist.

A lesson from another repository stays there. What it teaches can be a line in a shared skill.

See also: [design-notes.md](design-notes.md) · [known-limits.md](known-limits.md) · [inside
helen](00-INDEX.md)
