# Lessons learned

_Last modified: 2027-01-01_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page lists mistakes that were made in helen, with a rule that prevents each one. The
lessons are grouped by the moment at which they apply, so read the group for the work that
you are about to do.

[Keeping a lessons page](../guides/keeping-a-lessons-page.md) explains the parts of an entry.

## Contents

- [Before you write or change a skill's script](#before-you-write-or-change-a-skills-script)
- [Before you change `helen.py`](#before-you-change-helenpy)
- [Before you change a hook](#before-you-change-a-hook)
- [Before you change a workflow](#before-you-change-a-workflow)
- [Before you write a test](#before-you-write-a-test)
- [Before you write docs or a skill](#before-you-write-docs-or-a-skill)
- [Before you give the user a command](#before-you-give-the-user-a-command)
- [Add a lesson](#add-a-lesson)

## Before you write or change a skill's script

- **§2** An incomplete search is not an empty one — Use different exit statuses for "found nothing" and "could not search everything". Seen: 2026-12-24, `find_records.py` reported "nothing matched" after a search that a shallow clone or a result limit had cut short (333c637). Home: `wiki/internals/writing-a-script.md`. Enforced: `tests/test_find_records.py`, for that script.
- **§4** Cloud sessions refuse most `gh` commands — Use `gh api` for every request to GitHub. Seen: 2026-12-25, `worktree.py prune` used `gh pr list`. Cloud sessions refuse that command, so `prune` found no merged pull requests there (ce7d59f, 7ce15fc). Home: `wiki/internals/writing-a-script.md`. Enforced: the stand-in for `gh` in `tests/test_worktree.py`, which refuses `gh pr`.
- **§5** A rebase makes new commits — Use a merge commit if another open pull request contains the commits. Seen: 2026-12-25, `ship.py` merged a pull request by rebase while another open pull request contained the same commits. The second one then had conflicts (cde10a5). Home: `.agents/skills/ship/SKILL.md`. Enforced: `tests/test_ship.py`.
- **§6** An edited review keeps its date — Compare the text of a review to find out whether it changed. Seen: 2026-12-25, `ship.py land` used the date of a review to detect changes. GitHub does not give an edited review a new date (68546cc). Home: `wiki/internals/writing-a-script.md`. Enforced: `tests/test_ship.py`.
- **§7** An argument has a limited length — Pass long text in a file or on standard input. Seen: 2026-12-25, `ship.py` passed a long description as an argument. The command failed after the branch was already pushed (b713fb6). Home: `wiki/internals/writing-a-script.md`. Enforced: `tests/test_ship.py`.
- **§8** Python and git end lines differently — Split text with `split("\n")`. Seen: 2026-12-25, `find_change.py` missed text after a form feed, because Python's `splitlines()` splits lines there and git does not (dc9af42). Home: `wiki/internals/writing-a-script.md`. Enforced: `tests/test_find_change.py`, for that script.
- **§9** Git adds the time of day to a date — Add a time to each date that you pass to git. Seen: 2026-12-25, `concepts.py suggest` missed commits from the first day of its range, because git added the current time to the date (7b4333f). Home: `wiki/internals/writing-a-script.md`. Enforced: `tests/test_concepts.py`, for that script.
- **§14** An empty answer can come from a broken lookup — Look up something that is known to exist first, and stop if it is not found. Seen: 2026-12-26, `update_pins.py` found no security advisories, and nothing showed that the lookup could find one (c74f74c). Home: `wiki/internals/writing-a-script.md`. Enforced: `tests/test_update_pins.py`, for that script.
- **§15** A failed step after a merge is not a refusal — Use different exit statuses for "nothing was changed" and "changed, with something left to do". Seen: 2026-12-26, `ship.py land` returned 1 for a pull request that it had merged, because it could not delete the branch. A loop over six pull requests stopped there (dd54aeb). Home: `wiki/internals/writing-a-script.md`. Enforced: `tests/test_ship.py`.
- **§17** argparse keeps only the last value — Collect every value of an option that somebody can give twice, with `action="append"`. Seen: 2026-12-27, `helen.py check --repo one --repo two` read only the second repository and printed `ok`, although the first one had a problem (1e04407). Home: `wiki/internals/writing-a-script.md`. Enforced: `tests/test_helen.py`, for that command.
- **§18** A push can succeed and change nothing — Ask `origin` after a push that deletes a branch. Seen: 2026-12-27, `ship.py land` reported a deletion because `git push` exited with 0. A proxy can answer a push without passing it on (1e04407). Home: `wiki/internals/writing-a-script.md`. Enforced: `tests/test_ship.py`.
- **§19** Three backticks can be inline code — Treat a line as the start of a block of code only if no other backtick follows on it. Seen: 2026-12-27, `check_draft.py` and five other scripts took a line that starts with ` ```x``` ` for the start of a block, and did not read the rest of the text (1be7591). Home: `wiki/internals/writing-a-script.md`. Enforced: a test for each of those scripts.
- **§20** `--format` does not turn off the check of signatures — Pass `--no-show-signature` to `git log`. Seen: 2026-12-27, with `log.showSignature` set, git printed the check before the subject, and `ship.py open` counted two commits where there was one (1be7591). Home: `wiki/internals/writing-a-script.md`. Enforced: `tests/test_ship.py`, for that script.

## Before you change `helen.py`

- **§1** A link that `sync` did not create — Replace or remove a link only if it points into the config folder. Refuse if anything else is at the path. Seen: 2026-12-24, `sync` replaced a link in `.agents/skills/` that it had not created (a4f532d). Home: `scripts/helen.py`. Enforced: `tests/test_helen.py`.
- **§3** Claude Code reads only `.claude/skills` — Check that Claude Code can reach each skill through `.claude/skills`. Seen: 2026-12-25, `check` passed although Claude Code could not find the skills, because `.claude/skills` was a folder instead of a link (cfca5f9). Home: `scripts/helen.py`. Enforced: `tests/test_helen.py`.
- **§21** A write follows a link — Find out whether a path is a link before you write to it, and replace the link. Seen: 2026-12-27, `hooks sync` wrote to the file outside the repository that a link led to, and `check` compared only the name of that file (77ca3e7). Home: `scripts/helen.py`; `wiki/internals/writing-a-script.md`. Enforced: `tests/test_hooks.py`.
- **§26** helen's copy is not always the newer one — Compare the dates before a command replaces a file that helen did not write. Seen: 2026-12-27, a review of the history found that `add` never looked at the date of the skill that it removes (2b9c3f7). No newer edit had been lost. Home: `scripts/helen.py`; `book/src/how-it-works.md`. Enforced: `tests/test_helen.py`.

## Before you change a hook

- **§22** A hook sees the state from before the command — Follow what the earlier parts of a command do before you judge a later one. Seen: 2026-12-27, `git-guard` judged a command by the state before it, and did not count a stash that the same command restored, a switch or a reset (55eb5ff). Home: `managed-files/hooks/git-guard/git_guard.py`. Enforced: `tests/test_git_guard.py`.
- **§23** A hook that takes too long does not count — Start no program for each line of a command, and answer before the limit in the settings. Seen: 2026-12-27, `git-guard` needed 5 seconds for 100 lines that name git, and its limit is 30 seconds (0569fdb). Home: `managed-files/hooks/git-guard/git_guard.py`. Enforced: `tests/test_git_guard.py`.
- **§24** Examples that you think of are not enough — Compare a script that reads a language, such as shell or Markdown, with a program that knows it, on generated input. Seen: 2026-12-27, a comparison of `shell_vars.py` with bash, and of `check_draft.py` with a parser of CommonMark, found cases that the tests did not have (ab89c09). Home: `wiki/internals/developing.md`. Enforced: `tests/test_git_guard.py` compares `git_guard.py` with bash, on examples from such a comparison.
- **§25** A command is not a line — Read a command with `read_commands` of the git guard, or make one line of it before `grep` reads it. A backslash can join two lines, and a line can hold several commands. Seen: 2026-12-27, the hooks `nix-untracked` and `untrusted-output` read each line by itself (4f447bb). Home: `book/src/hooks-and-rules.md`. Enforced: `tests/test_reminders.py`.
- **§29** Not every message of the user is from the user — Skip an entry of the transcript that has `sourceToolUseID` when you look for the start of a turn. Seen: 2026-12-27, `choices-reminder` took the text of a skill that the agent had loaded for a new message, and missed the edits before it (9171b25). Home: `managed-files/hooks/choices-reminder/choices-reminder-stop.py`. Enforced: `tests/test_reminders.py`.
- **§32** A correction of a guard can let other commands pass — Compare the guard with the version before on many generated commands, and read each answer that got weaker. Seen: 2026-12-29, `git-guard` got two corrections that made it read a text in a better way. Each one also made it miss commands that it had asked about, while all tests passed (bd80f500, 4b7e50ad). Home: `scripts/compare_guards.py`; `wiki/internals/comparing-guards.md`. Enforced: `scripts/compare_guards.py`, in CI, for commands that it can write.
- **§33** A review finds one spelling at a time — Before you change how a guard reads a command, add the new forms to `compare_guards.py`, and see it find a mistake. After two rounds of review, ask the user whether to go on. Seen: 2026-12-29, a pull request for `git-guard` had nine rounds of review. The comparison did not make the forms that it was about, and found 100 weaker answers in a correction once it did (082f290f). Home: `scripts/compare_guards.py`; `wiki/internals/comparing-guards.md`. Enforced: none.

## Before you change a workflow

- **§28** GitHub runs a step with `bash -e` — Write `set +e` in a step that reads the exit status of a command afterwards. Seen: 2026-12-27, a step of `update-pins.yml` read `PIPESTATUS` after a command that can exit with 1. The step would have ended there, without its outputs (9171b25). Home: `AGENTS.md`, "Workflows in `managed-files/actions/`". Enforced: `tests/test_update_pins.py`, for that step.

## Before you write a test

- **§10** A slow CI runner needs more time — Give a test that expects success a long time limit. Seen: 2026-12-25, a test of `ship.py ready` had a time limit of 0.6 seconds, and failed on a slow CI runner (31525ab). Home: `wiki/internals/developing.md`. Enforced: none.

## Before you write docs or a skill

- **§11** Step numbers are cited in other files — Keep the number of a step once another file cites it, and search for citations when you move a skill. Seen: 2026-12-25, after a skill moved to helen, other files still named its old step numbers, which now belonged to different steps (d7b4c7b). Home: `AGENTS.md`; `.agents/skills/move-skill-to-helen/SKILL.md`. Enforced: none. `step_refs.py`, in the skill `move-skill-to-helen`, lists the citations.
- **§12** A doc can describe a command that nobody ran — Run a command before you write what it does. Seen: 2026-12-26, the README said that `helen.py --help` describes the format of a source file. The command prints only the first paragraph of that description (59f6748). Home: `wiki/meta/styleguide.md`. Enforced: none.
- **§13** No check judges the wording — Follow the skill `plain-prose` before you commit text that you wrote. Seen: 2026-12-26, the first version of the book and the wiki was committed without a read-through for "Writing plainly", and had to be rewritten (f0a6a22). Home: `AGENTS.md`; `.agents/skills/plain-prose/SKILL.md`. Enforced: none.
- **§16** Another session can write the same skill — Search the open pull requests and the branches before you start, and again before the merge. Seen: 2026-12-26, two sessions wrote `record-a-lesson` at the same time, and one version had to be taken out again (315d816). Home: `.agents/skills/move-skill-to-helen/SKILL.md`. Enforced: none.
- **§27** No repository is right by default — Find out when and why each repository changed a rule before you correct one of them, and do not assume that helen's wording is the right one. Seen: 2026-12-27, a review took helen's rule for descriptions of skills as the right one, and had not looked at the dates in `factcheck` and `nixos-configs` (2b9c3f7). Home: `AGENTS.md`. Enforced: none.
- **§31** A section can need its heading — Begin each section with a sentence that names its subject, before a table, a block of code or a numbered list. Seen: 2026-12-28, sections of the README, the book and the wiki began with a table or a command and no text, although the rule about headings was in `AGENTS.md`. Home: `AGENTS.md`; `.agents/skills/plain-prose/SKILL.md`. Enforced: `tests/test_docs.py`, except for wording that needs the heading.

- **§34** A heredoc ends at the first line with its delimiter — Write a text that holds a heredoc with a file tool. Seen: 2027-01-01, an agent wrote an issue body with an example heredoc through a heredoc of the same delimiter. The outer one ended at the inner `EOF`, and bash stopped with "unexpected EOF while looking for matching". Home: none, because the rule applies to every shell command and `AGENTS.md` does not have it. Enforced: none.

## Before you give the user a command

- **§30** [A pasted command runs in the folder of that terminal](lessons-learned/30-a-pasted-command-runs-in-the-folder-of-that-terminal.md) — Name the repository in a command that changes one, with its full path, as in `git -C /full/path remote set-url origin <url>`. Seen: 2026-12-28, an agent gave the user `git remote set-url origin git@github.com:NireBryce/helen.git` to correct a typo in helen's `origin`. The user pasted it into a terminal that was open in `nixos-configs`. The `origin` of `nixos-configs` then pointed to helen, helen kept the typo, and git printed nothing (faaded4). Home: `managed-files/hooks/git-guard/git_guard.py`; `managed-files/hooks/remote-path/remote-path-stop.py`. Enforced: the hooks `git-guard` and `remote-path`, for `git remote set-url`.

## Add a lesson

Follow the skill
[`record-a-lesson`](../../.agents/skills/record-a-lesson/SKILL.md). These
rules apply only to this page:

- Name the commit that corrected the mistake after "Seen".
- Every lesson needs a Home. `factcheck check` fails if "Home" is empty or names a file
  that does not exist.

Do not add lessons from other repositories.

See also: [design-notes.md](design-notes.md) · [known-limits.md](known-limits.md) ·
[changing helen](00-INDEX.md)
