# Recent concepts

_Last modified: 2026-12-26_

This page defines the terms that helen made up, the newest first. Older ones move to the
[glossary](glossary.md) when the page gets long. Skill `wiki-concepts` has the form of an entry,
and says how to add one.

_Last swept for new concepts: 2026-12-26_

## Entries

### Kind
_Introduced: 2026-12-26 · Checked: 2026-12-26_

One of the four sorts of file that `helen.py` writes beside skills: workflows, templates, hooks
and rules. Each has a table in `config.toml`, a command with `list`, `compare`, `sync` and
`check`, and a lock file. They share their code.

Where: `scripts/helen.py`, `book/src/config.md`
Anchor: `class Kind`

### Key
_Introduced: 2026-12-26 · Checked: 2026-12-26_

What `compare` prints, and `sync --seen` takes, when a file that helen did not write would
change. It is a hash of the old file and the new one, so it fits only the change that was shown.

Where: `scripts/helen.py`, `book/src/how-it-works.md`
Anchor: `--seen KEY`

### Pin
_Introduced: 2026-12-26 · Checked: 2026-12-26_

The full commit and the version of a GitHub Action, in `actions/pins.toml`. `actions sync` writes
it into every workflow of a repository that uses the action, because a tag can be moved and a
commit cannot.

Where: `actions/pins.toml`, `scripts/helen.py`
Anchor: `def read_pins`

### Setting line
_Introduced: 2026-12-26 · Checked: 2026-12-26_

A line that starts with `#: ` in a file that helen fills in. It names a setting with its default,
where the file goes, or when a hook runs. It is for `helen.py`, and is not written.

Where: `scripts/helen.py`, `wiki/internals/setting-lines.md`
Anchor: `def split_template`

### Source
_Introduced: 2026-12-26 · Checked: 2026-12-26_

Where the files of a kind come from: helen, another repository on GitHub, or a `.toml` file in the
repository that lists them. A repository of another owner has to be in `trusted` too.

Where: `scripts/helen.py`, `book/src/config.md`
Anchor: `def load_setup`

### Trial
_Introduced: 2026-12-25 · Checked: 2026-12-26_

A run in which an agent follows a skill on a throwaway repository, from an ordinary request that
does not name the skill. It shows whether the skill is found and followed. It uses the user's
account.

Where: `.agents/skills/move-skill-to-helen/scripts/try_skill.py`
Anchor: `try_skill.py --skill NAME`

### Config folder
_Introduced: 2026-12-24 · Checked: 2026-12-26_

The folder `.helen/` or `.agents/.helen/` in a repository that uses helen. It has the list of
what to copy, the settings, the extensions, the copies and the lock files.

Where: `scripts/helen.py`, `book/src/config.md`
Anchor: `CONFIG_DIRS`

### Extension
_Introduced: 2026-12-24 · Checked: 2026-12-26_

The file in which a repository says what it adds to a shared skill, or does differently. The first
step of each shared skill tells the agent to read it. It is read from the repository that is being
changed, and not from the one that the skill is in.

Where: `AGENTS.md`, `wiki/guides/writing-an-extension.md`
Anchor: `skills/extensions/<name>.md`

### Local skill
_Introduced: 2026-12-24 · Checked: 2026-12-26_

A skill that only one repository has, in `skills/local/` of its config folder. `sync` links it
beside the shared ones, and never changes it.

Where: `scripts/helen.py`
Anchor: `def local_skills`

### Lock file
_Introduced: 2026-12-24 · Checked: 2026-12-26_

What `sync` writes to record the commit that the copies came from, and a hash of each file.
`check` compares the files with it. Skills have `lock.json`, and each kind has its own.

Where: `scripts/helen.py`, `book/src/config.md`
Anchor: `lock.json`

### Shared skill
_Introduced: 2026-12-24 · Checked: 2026-12-26_

A skill in one of helen's plugins, written so that it is true in a repository that its authors
have never seen. What holds in one repository only is in that repository's extension.

Where: `AGENTS.md`
Anchor: `What belongs in a shared skill`

### Rung
_Introduced: 2026-12-14 · Checked: 2026-12-26_

How far a change was checked: *read*, *installed* or *ran*. A report names the one that was
reached, so that "verified" does not say more than somebody saw.

Where: `AGENTS.md`
Anchor: `Say which rung you reached`
