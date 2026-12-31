# Recent concepts

_Last modified: 2026-12-31_

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page defines terms that helen introduced, with the newest first. If the page gets
longer than its word limit, `concepts.py rotate` moves the oldest entries to the
[glossary](glossary.md). The skill `wiki-concepts` explains how to add an entry.

_Last swept for new concepts: 2026-12-26_

## Entries

### Base
_Introduced: 2026-12-31 · Checked: 2026-12-31_

A base is helen's text of a rule that a repository replaces or drops, as it was at the last sync
without a finding. `portals sync` writes it to `portals/base/` in the config folder. A finding
shows how helen's text differs from it.

Where: `scripts/helen.py`, `book/src/portals.md`
Anchor: `def base_of`

### Compiled skill
_Introduced: 2026-12-29 · Checked: 2026-12-31_

A compiled skill is a shared skill with the extension of one repository at its end. `portals
sync` writes it to `skills/compiled/` in the config folder, and links it in place of the
unchanged copy.

Where: `scripts/helen.py`, `book/src/portals.md`
Anchor: `def compiled_skill`

### Portal
_Introduced: 2026-12-29 · Checked: 2026-12-29_

A portal is a passage of an `AGENTS.md` that has a file of its own. A shared portal comes from
helen and consists of named rules. A local portal belongs to one repository, and can replace a
rule. `portals sync` compiles the file from both. The markers of a portal have the keyword
`block`.

Where: `scripts/helen.py`, `book/src/portals.md`
Anchor: `class Portals`

### Finding
_Introduced: 2026-12-29 · Checked: 2026-12-29_

A finding says that the text of a repository and helen's text for the same rule differ, and that
helen cannot tell which one should stay. `portals decide` settles it.

Where: `scripts/helen.py`, `book/src/portals.md`
Anchor: `def finding`

### Kind
_Introduced: 2026-12-26 · Checked: 2026-12-29_

Kind is the name in `helen.py` for a type of file that it can write, other than skills.
The kinds are workflows, templates, hooks, rules, checks and portals. Each kind has a table in
`config.toml`, a lock file, and the commands `list`, `compare`, `sync` and `check`.

Where: `scripts/helen.py`, `book/src/config.md`
Anchor: `class Kind`

### Key
_Introduced: 2026-12-26 · Checked: 2026-12-27_

A key confirms a change to a file that helen did not write. `compare` prints the key
together with the change, and `sync --seen <key>` makes the change. The key is a hash of
the old and the new content, so it is valid only for that change.

Where: `scripts/helen.py`, `book/src/how-it-works.md`
Anchor: `--seen KEY`

### Pin
_Introduced: 2026-12-26 · Checked: 2026-12-27_

A pin is the commit that helen uses for a GitHub Action, with its version.
`managed-files/actions/pins.toml` lists the pins, and `actions sync` writes them into the workflows of
a repository. A pin is a commit because the owner of an action can move a tag to a
different commit.

Where: `managed-files/actions/pins.toml`, `scripts/helen.py`
Anchor: `def read_pins`

### Setting line
_Introduced: 2026-12-26 · Checked: 2026-12-27_

A setting line starts with `#: ` in one of helen's workflows, templates, hooks, rules or
checks. It declares, for example, a setting, the path of the file, or when a hook runs.
`helen.py` reads these lines and leaves them out of the copies.

Where: `scripts/helen.py`, `wiki/internals/setting-lines.md`
Anchor: `def split_template`

### Source
_Introduced: 2026-12-26 · Checked: 2026-12-27_

The source is the place that helen copies files from. It is helen itself, another
repository on GitHub, or a TOML file in your own repository that lists the files. A
repository of a different owner also has to be listed in `trusted`.

Where: `scripts/helen.py`, `book/src/config.md`
Anchor: `def load_setup`

### Trial
_Introduced: 2026-12-25 · Checked: 2026-12-27_

In a trial, an agent gets an ordinary request in a temporary repository. The trial shows
whether the agent finds the right skill and follows it. `try_skill.py` runs a trial,
which uses the user's account.

Where: `.agents/skills/move-skill-to-helen/scripts/try_skill.py`
Anchor: `try_skill.py --skill NAME`

### Config folder
_Introduced: 2026-12-24 · Checked: 2026-12-27_

The config folder contains helen's files in a repository that uses it: `config.toml`,
the extensions, the copied and the local skills, a copy of `helen.py`, and the lock files.
Its path is `.helen/` or `.agents/.helen/`.

Where: `scripts/helen.py`, `book/src/config.md`
Anchor: `CONFIG_DIRS`

### Extension
_Introduced: 2026-12-24 · Checked: 2026-12-27_

An extension is a file in which a repository writes what it adds to a shared skill, or
does differently. The first step of the skill tells the agent to read the extension of
the repository that it is changing.

Where: `AGENTS.md`, `wiki/guides/writing-an-extension.md`
Anchor: `skills/extensions/<name>.md`

### Local skill
_Introduced: 2026-12-24 · Checked: 2026-12-27_

A local skill is a skill that only one repository has, in `skills/local/` in its config
folder. `sync` links it into `.agents/skills/` next to the shared skills, and never
changes it.

Where: `scripts/helen.py`
Anchor: `def local_skills`

### Lock file
_Introduced: 2026-12-24 · Checked: 2026-12-27_

A lock file records the commit that helen copied files from, and a hash of each copied
file. `check` compares the files with the hashes. The skills have the lock file
`lock.json`, and workflows, templates, hooks, rules, checks and portals each have their own.

Where: `scripts/helen.py`, `book/src/config.md`
Anchor: `lock.json`

### Shared skill
_Introduced: 2026-12-24 · Checked: 2026-12-27_

A shared skill is a skill in one of helen's plugins. Its files are in `.agents/skills/`,
and the plugin holds a link to them. Everything in it is true for any
repository. What is true for only one repository goes into that repository's extension.

Where: `AGENTS.md`
Anchor: `What belongs in a shared skill`

### Rung
_Introduced: 2026-12-14 · Checked: 2026-12-27_

A rung says how thoroughly a change was tested: *read*, *installed* or *ran*. A report
names the highest rung that was reached, because "verified" alone does not say what was
done.

Where: `AGENTS.md`
Anchor: `Say which rung you reached`
