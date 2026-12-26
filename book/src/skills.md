# The skills

Each skill's `SKILL.md` says when to use it and gives the steps. This page says what each
one is for, and which settings its scripts read. To take one, put its name on the list
`skills` in [`config.toml`](config.md), or install its plugin.

A script runs with Python 3.11 and prints its own help with `--help`. Its full description
is the text at the top of the file.

## agent-workflow

Working in a repository as an agent.

| Skill | For | Scripts |
| --- | --- | --- |
| [`boyscouting`](../../plugins/agent-workflow/skills/boyscouting/SKILL.md) | fixing something small beside a change, and leaving the rest alone | |
| [`boyscouting-all`](../../plugins/agent-workflow/skills/boyscouting-all/SKILL.md) | sweeping a whole repository for small cleanups, in one scoped change | |
| [`fact-hygiene`](../../plugins/agent-workflow/skills/fact-hygiene/SKILL.md) | writing facts, dates and cross-references that do not go stale | |
| [`git-archaeology`](../../plugins/agent-workflow/skills/git-archaeology/SKILL.md) | finding the commit that changed something, through renames | `find_change.py` |
| [`handoff`](../../plugins/agent-workflow/skills/handoff/SKILL.md) | handing work to a fresh session through a pull request, and picking one up | `check_handoff.py`, `read_handoff.py` |
| [`investigate-bug`](../../plugins/agent-workflow/skills/investigate-bug/SKILL.md) | taking a reported bug from a search for a record to a failing test and a fix | `find_records.py` |
| [`planted-defects`](../../plugins/agent-workflow/skills/planted-defects/SKILL.md) | showing that a checker still catches what it should | |
| [`propose-issue`](../../plugins/agent-workflow/skills/propose-issue/SKILL.md) | drafting an issue for a bug found along the way, and asking before filing it | `check_draft.py`, `find_issues.py` |
| [`ship`](../../plugins/agent-workflow/skills/ship/SKILL.md) | landing work through a pull request, one question to the user, the merge and the cleanup | `ship.py` |
| [`task-report`](../../plugins/agent-workflow/skills/task-report/SKILL.md) | keeping long evidence in a file while its task is open | |
| [`use-a-worktree`](../../plugins/agent-workflow/skills/use-a-worktree/SKILL.md) | doing work that branches or commits in its own git worktree | `worktree.py` |

## docs-hygiene

Keeping docs and comments clear and true.

| Skill | For | Scripts |
| --- | --- | --- |
| [`docs-audit-all`](../../plugins/docs-hygiene/skills/docs-audit-all/SKILL.md) | auditing every doc of a repository, with agents that each own some files | `doc_drift.py`, `doc_partition.py`, `docscope.py` |
| [`docs-sync`](../../plugins/docs-hygiene/skills/docs-sync/SKILL.md) | correcting the docs that a change made false, in the same change | |
| [`explain-tricky-code`](../../plugins/docs-hygiene/skills/explain-tricky-code/SKILL.md) | writing comments that teach code whose design is hard to follow | |
| [`new-wiki-page`](../../plugins/docs-hygiene/skills/new-wiki-page/SKILL.md) | creating a wiki page in the right form, and linking it | |
| [`trim-docs`](../../plugins/docs-hygiene/skills/trim-docs/SKILL.md) | tightening docs without losing a fact or breaking what links to them | |
| [`wiki-concepts`](../../plugins/docs-hygiene/skills/wiki-concepts/SKILL.md) | keeping a page of new concepts and a glossary, and checking them | `concepts.py` |
| [`wiki-fact-check`](../../plugins/docs-hygiene/skills/wiki-fact-check/SKILL.md) | checking a chosen set of docs against the code, with agents that only read | |
| [`wiki-history-sweep`](../../plugins/docs-hygiene/skills/wiki-history-sweep/SKILL.md) | moving the story of a solved problem off a wiki page | `history_candidates.py` |

## nix-flakes

Working on a Nix flake.

| Skill | For | Scripts |
| --- | --- | --- |
| [`new-flake-input`](../../plugins/nix-flakes/skills/new-flake-input/SKILL.md) | adding or bumping one flake input, and proving that its check runs | `lock_changes.py` |

## Skills that work together

Some skills send the agent to another one. Take these together, or say in an extension what
to do instead:

- `ship`, `handoff` and most others that change files send it to `use-a-worktree`.
- `boyscouting`, `investigate-bug` and `docs-sync` send it to `propose-issue`, for a bug
  that is not part of the task.
- `boyscouting-all` uses the bar that `boyscouting` sets.
- `new-wiki-page`, `docs-sync` and `wiki-concepts` send it to `fact-hygiene`.

## Settings

A script reads the table of its skill in `config.toml`. Every key is optional.

### `[use-a-worktree]`

| Key | Default | Meaning |
| --- | --- | --- |
| `base` | the branch that `origin/HEAD` names | where new branches start, such as `"origin/main"` |
| `root` | `".claude/worktrees"` | the directory for worktrees, from the main checkout. The variable `AGENT_SCRATCH` wins over it. git has to ignore it when it is in the repository |
| `protected` | `[]` | more branches whose worktree is never removed. `main`, `master`, the base and the default branch are always protected |

### `[ship]`

| Key | Default | Meaning |
| --- | --- | --- |
| `repo` | the remote `origin` | `owner/name` on GitHub |
| `base` | the default branch | the branch that work lands on |
| `protected` | `[]` | more branches that are never deleted |
| `method` | `"auto"` | how to merge: `"merge"`, `"rebase"`, `"squash"`, or `"auto"`, which rebases one commit and makes a merge commit for several |
| `checks` | `true` | `false` for a repository that runs no checks |
| `remove-worktree` | `false` | `true` to remove the worktree of the branch after it landed |

### `[handoff]`

| Key | Default | Meaning |
| --- | --- | --- |
| `repo` | the remote `origin` | `owner/name` on GitHub |
| `base` | the default branch | the branch that the pull request goes to |
| `protected` | `[]` | more branches that never take a commit directly |
| `sections` | `["What changed", "Why", "Verified", "Open", "Next"]` | the headings that a note must have |
| `first-line` | none | what the note must start with |
| `last-line` | `"🤖 Generated by an LLM agent"` | what it must end with |

### `[propose-issue]`

| Key | Default | Meaning |
| --- | --- | --- |
| `repo` | the remote `origin` | the repository to file in, as `owner/name` |
| `headings` | `["Problem", "Proposal"]` | the headings that an issue may have |
| `first-line` | none | what the issue must start with |
| `last-line` | `"🤖 Generated by an LLM agent"` | what it must end with |

### `[wiki-concepts]`

| Key | Default | Meaning |
| --- | --- | --- |
| `recent` | `"wiki/concepts/recent.md"` | the page of new concepts |
| `glossary` | `"wiki/concepts/glossary.md"` | the page that older ones move to |
| `words` | `1000` | how many words the page of new concepts may have |
| `added` | `["*.md"]` | where to look for new terms, as git pathspecs |

### `[wiki-history-sweep]`

| Key | Default | Meaning |
| --- | --- | --- |
| `wiki` | `"wiki"` | the directory of the wiki |
| `skip` | `["*-for-agents.md", "*-history.md"]` | pages to leave out |
| `companion` | `["*"]` | pages whose history goes into `<page>-history.md` beside them. For any other page a person chooses |

### `[docs-audit-all]`

| Key | Default | Meaning |
| --- | --- | --- |
| `docs` | the Markdown files at the top and in `docs/`, `doc/` and `wiki/`, and the rules, skills and extensions | which docs there are, as git pathspecs |
| `areas` | `[]` | names of topics, to keep a rule file with the docs of its topic |

### `[new-flake-input]`

| Key | Default | Meaning |
| --- | --- | --- |
| `flake` | the top of the repository | the directory of the flake |

### `[move-skill]`

This one is for `move-skill-to-helen`, a skill that is only for work on helen. It is read from
the repository that a skill comes from.

| Key | Default | Meaning |
| --- | --- | --- |
| `private` | none; the skill's script does not run without it | names that must not be published, such as hosts and accounts |
