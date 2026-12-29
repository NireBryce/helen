# The skills

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page lists helen's skills by plugin, and the settings that their scripts read. To
use a skill, add its name to `skills` in [`config.toml`](config.md), or install its
plugin. The link in each row leads to the skill itself, which has the steps.

`--help` prints the options of a script. The text at the top of the script describes
everything that it does and refuses.

## agent-workflow

The plugin `agent-workflow` has skills for working in a repository as an agent:

| Skill | For | Scripts |
| --- | --- | --- |
| [`boyscouting`](../../plugins/agent-workflow/skills/boyscouting/SKILL.md) | fixing something small beside a change, and leaving the rest alone | |
| [`boyscouting-all`](../../plugins/agent-workflow/skills/boyscouting-all/SKILL.md) | sweeping a whole repository for small cleanups, in one scoped change | |
| [`fact-hygiene`](../../plugins/agent-workflow/skills/fact-hygiene/SKILL.md) | writing facts, dates and cross-references that do not go stale | |
| [`git-archaeology`](../../plugins/agent-workflow/skills/git-archaeology/SKILL.md) | finding the commit that changed something, through renames | `find_change.py` |
| [`guards-without-hooks`](../../plugins/agent-workflow/skills/guards-without-hooks/SKILL.md) | asking the guard hooks about a command, in a program that does not run them | `guard_check.py` |
| [`handoff`](../../plugins/agent-workflow/skills/handoff/SKILL.md) | handing work to a fresh session through a pull request, and picking one up | `check_handoff.py`, `read_handoff.py` |
| [`handling-contributions`](../../plugins/agent-workflow/skills/handling-contributions/SKILL.md) | reviewing somebody else's pull request, adding fixes to it, and merging it with credit for them | |
| [`investigate-bug`](../../plugins/agent-workflow/skills/investigate-bug/SKILL.md) | taking a reported bug from a search for an existing record to a failing test and a fix | `find_records.py` |
| [`maintenance-schedule`](../../plugins/agent-workflow/skills/maintenance-schedule/SKILL.md) | keeping the dates on which tokens, keys and certificates expire | |
| [`planted-defects`](../../plugins/agent-workflow/skills/planted-defects/SKILL.md) | showing that a checker still catches what it should | |
| [`propose-issue`](../../plugins/agent-workflow/skills/propose-issue/SKILL.md) | drafting an issue for a bug found along the way, and asking before filing it | `check_draft.py`, `find_issues.py` |
| [`record-a-lesson`](../../plugins/agent-workflow/skills/record-a-lesson/SKILL.md) | writing down a mistake or a surprise, with a rule that prevents it, for the next session | |
| [`repo-status`](../../plugins/agent-workflow/skills/repo-status/SKILL.md) | listing what is due: newer files in helen, old dates, open pull requests and docs whose code changed | `repo_status.py` |
| [`security-release`](../../plugins/agent-workflow/skills/security-release/SKILL.md) | suggesting a release after a security fix, and making it when the user agrees | |
| [`ship`](../../plugins/agent-workflow/skills/ship/SKILL.md) | landing work through a pull request, one question to the user, the merge and the cleanup | `ship.py` |
| [`sort-portals`](../../plugins/agent-workflow/skills/sort-portals/SKILL.md) | sorting the rules of an `AGENTS.md` into [shared and local portals](portals.md), and deciding which text to keep | |
| [`suggest-features`](../../plugins/agent-workflow/skills/suggest-features/SKILL.md) | suggesting a feature for a tool when a missing one cost the agent extra steps, and filing it when asked | |
| [`task-report`](../../plugins/agent-workflow/skills/task-report/SKILL.md) | keeping long evidence in a file while its task is open | |
| [`use-a-worktree`](../../plugins/agent-workflow/skills/use-a-worktree/SKILL.md) | doing work that branches or commits in its own git worktree | `worktree.py` |

## docs-hygiene

The plugin `docs-hygiene` has skills for keeping docs and comments clear and true:

| Skill | For | Scripts |
| --- | --- | --- |
| [`docs-audit-all`](../../plugins/docs-hygiene/skills/docs-audit-all/SKILL.md) | auditing every doc of a repository, with agents that each own some files | `doc_drift.py`, `doc_partition.py`, `docscope.py` |
| [`docs-sync`](../../plugins/docs-hygiene/skills/docs-sync/SKILL.md) | correcting the docs that a change made false, in the same change | |
| [`explain-tricky-code`](../../plugins/docs-hygiene/skills/explain-tricky-code/SKILL.md) | writing comments that teach code whose design is hard to follow | |
| [`new-wiki-page`](../../plugins/docs-hygiene/skills/new-wiki-page/SKILL.md) | creating a wiki page in the right form, and linking it | |
| [`plain-prose`](../../plugins/docs-hygiene/skills/plain-prose/SKILL.md) | writing or rewriting text so that a reader understands each sentence on the first read | `comments.py` |
| [`trim-docs`](../../plugins/docs-hygiene/skills/trim-docs/SKILL.md) | tightening docs without losing a fact or breaking what links to them | |
| [`wiki-concepts`](../../plugins/docs-hygiene/skills/wiki-concepts/SKILL.md) | keeping a page of new concepts and a glossary, and checking them | `concepts.py` |
| [`wiki-fact-check`](../../plugins/docs-hygiene/skills/wiki-fact-check/SKILL.md) | checking a chosen set of docs against the code, with agents that only read | |
| [`wiki-history-sweep`](../../plugins/docs-hygiene/skills/wiki-history-sweep/SKILL.md) | moving the story of a solved problem off a wiki page | `history_candidates.py` |

## nix-flakes

The plugin `nix-flakes` has skills for working on a Nix flake:

| Skill | For | Scripts |
| --- | --- | --- |
| [`new-flake-input`](../../plugins/nix-flakes/skills/new-flake-input/SKILL.md) | adding or bumping one flake input, and proving that its check runs | `lock_changes.py` |

## Skills that work together

Some skills tell the agent to use another skill. If you copy only one of the two, write
in its extension what the agent should do instead. These are the main cases. The `SKILL.md`
of a skill names every other skill that it uses.

- `ship`, `handoff` and most other skills that change files use `use-a-worktree`.
- `suggest-features` uses `propose-issue` to file an issue.
- `boyscouting`, `investigate-bug` and `docs-sync` use `propose-issue` for a bug that is
  not part of the task.
- `boyscouting-all` applies the limits on a cleanup that `boyscouting` defines.
- `new-wiki-page`, `docs-sync` and `wiki-concepts` use `fact-hygiene`.

## Settings

The script of a skill reads its settings from a table in `config.toml` that has the name
of the skill. Every setting is optional, except `private` in `[move-skill]`. A skill
that is not listed here has no settings.

### `[use-a-worktree]`

The skill `use-a-worktree` has these settings:

| Key | Default | Meaning |
| --- | --- | --- |
| `base` | the branch that `origin/HEAD` names | where new branches start, such as `"origin/main"` |
| `root` | `".claude/worktrees"` | the folder for worktrees, relative to the main checkout. If it is inside the repository, git has to ignore it. The environment variable `AGENT_SCRATCH` overrides this setting |
| `protected` | `[]` | branches whose worktree is never removed, in addition to `main`, `master`, the base branch and the default branch |

### `[ship]`

The skill `ship` has these settings:

| Key | Default | Meaning |
| --- | --- | --- |
| `repo` | the remote `origin` | `owner/name` on GitHub |
| `base` | the default branch | the branch that work lands on |
| `promote-to` | none | the branch that `base` is brought to with `--promote`, such as `"main"`. Both branches stay |
| `protected` | `[]` | branches that are never deleted, in addition to `main`, `master`, `base` and the default branch |
| `method` | `"auto"` | how to merge: `"merge"`, `"rebase"`, `"squash"` or `"auto"`. `"auto"` rebases a single commit, and uses a merge commit for several. It also uses a merge commit if another open pull request is based on this one or has its commits |
| `checks` | `true` | set it to `false` if the repository has no CI checks |
| `remove-worktree` | `false` | set it to `true` to remove the branch's worktree after the merge, with the files in it that git ignores |

### `[handoff]`

The skill `handoff` has these settings:

| Key | Default | Meaning |
| --- | --- | --- |
| `repo` | the remote `origin` | `owner/name` on GitHub |
| `base` | the default branch | the branch that the pull request goes to |
| `protected` | `[]` | branches that nobody commits to directly, in addition to `base` |
| `sections` | `["What changed", "Why", "Verified", "Open", "Next"]` | the headings that the handoff note must have |
| `first-line` | none | the first line that the note must have |
| `last-line` | `"🤖 Generated by an LLM agent"` | the last line that the note must have |

### `[propose-issue]`

The skill `propose-issue` has these settings:

| Key | Default | Meaning |
| --- | --- | --- |
| `repo` | the remote `origin` | the repository to file in, as `owner/name` |
| `headings` | `["Problem", "Proposal"]` | the headings that an issue may have |
| `first-line` | none | the first line that the issue must have |
| `last-line` | `"🤖 Generated by an LLM agent"` | the last line that the issue must have |

### `[wiki-concepts]`

The skill `wiki-concepts` has these settings:

| Key | Default | Meaning |
| --- | --- | --- |
| `recent` | `"wiki/concepts/recent.md"` | the page of new concepts |
| `glossary` | `"wiki/concepts/glossary.md"` | the page that older concepts move to |
| `words` | `1000` | the largest number of words on the page of new concepts |
| `added` | `["*.md"]` | the files to search for new terms, as git pathspecs |

### `[wiki-history-sweep]`

The skill `wiki-history-sweep` has these settings:

| Key | Default | Meaning |
| --- | --- | --- |
| `wiki` | `"wiki"` | the directory of the wiki |
| `skip` | `["*-for-agents.md", "*-history.md"]` | pages to leave out |
| `companion` | `["*"]` | pages whose history moves to a file `<page>-history.md` in the same folder. For any other page, a person decides where it goes |

### `[repo-status]`

The skill `repo-status` has these settings:

| Key | Default | Meaning |
| --- | --- | --- |
| `helen-days` | `7` | how many days after the last comparison with helen its files are due, if helen has newer commits |
| `pull-days` | `7` | after how many days an open pull request is due |
| `expires-days` | `21` | how many days before its expiry date something is due |
| `drift-score` | `2` | the score that makes a doc due. A file that changed after the doc adds 1 if only this doc cites it, and less if other docs cite it too. For a doc that cites only folders, a folder counts as a file does |
| `dates` | `["Last checked: 90"]` | labels of dates in Markdown files, each with the number of days after which the date is due |
| `exclude` | `[]` | starts of paths that are not read |
| `command` | the path of the script | the command that shows the whole list in this repository, such as `just repo-status` |

### `[docs-audit-all]`

The skill `docs-audit-all` has these settings:

| Key | Default | Meaning |
| --- | --- | --- |
| `docs` | the Markdown files at the top and in `docs/`, `doc/` and `wiki/`, and the rules, skills and extensions | the files to audit, as git pathspecs |
| `areas` | `[]` | names of topics. A rule file about a topic goes to the agent that audits the docs of that topic |

### `[new-flake-input]`

The skill `new-flake-input` has these settings:

| Key | Default | Meaning |
| --- | --- | --- |
| `flake` | the top of the repository | the directory of the flake |

### `[move-skill]`

`move-skill-to-helen` moves a skill from another repository into helen, and exists only
in helen. It reads this table from the repository that the skill comes from.

| Key | Default | Meaning |
| --- | --- | --- |
| `private` | none; the setting is required | names that must not be published, such as hosts and accounts |
