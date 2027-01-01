# The config folder

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

helen's files in your repository are in one folder, `.helen/`. You can use
`.agents/.helen/` instead. If both have a `config.toml`, helen stops with an error.

## The files in it

The config folder can contain these files. You write some of them, and `helen.py` writes
the others:

| Path in the folder | Written by | Contains |
| --- | --- | --- |
| `config.toml` | you | the list of files to copy, and the settings |
| `skills/extensions/<name>.md` | you | what your repository adds to the shared skill `<name>` |
| `skills/local/<name>/` | you | a skill that only your repository has |
| `skills/remote/<name>/` | `sync` | an exact copy of a shared skill |
| `portals/local/<name>.md` | you | a [local portal](portals.md) of your `AGENTS.md`. The first `portals sync` can write it from an existing file |
| `portals/shared/<name>.md` | `portals sync` | an exact copy of a shared portal |
| `portals/skill-steps/<skill>/<number>.md` | you | your text for [a step of a skill](portals.md#change-a-step-of-a-skill) |
| `portals/base/<name>.md` | `portals sync` and `portals decide` | helen's text of a rule that you replace or drop, as it was before, for [findings](portals.md#when-your-text-and-helens-differ) |
| `skills/compiled/<name>/` | `portals sync` | a shared skill with your extension [in it](portals.md#compile-a-skill-with-its-extension) |
| `helen.py` | `sync` | a copy of the script, so that you can run it without a helen checkout |
| `lock.json` | `sync` | the commit and the [version](how-it-works.md#versions) of helen that the skills came from, the day on which they were last compared with helen's newest commit, and a hash of each copied file |
| `actions-lock.json` | `actions sync` | the commit, the day and the hashes for the workflows, and the versions of the actions |
| `templates-lock.json` | `templates sync` | the commit, the day and the hashes for the templates |
| `hooks-lock.json` | `hooks sync` | the commit, the day and the hashes for the hooks, and the events that run them |
| `rules-lock.json` | `rules sync` | the commit, the day and the hashes for the rules |
| `checks-lock.json` | `checks sync` | the commit, the day and the hashes for the checks |
| `portals-lock.json` | `portals sync` | the commit, the day and the hashes for the portals and the compiled file, and the [findings](portals.md#when-your-text-and-helens-differ) with your decisions |

Commit all of these files. Edit only the ones that you write: `helen.py check` fails
when somebody changed a file that `sync` wrote.

## `config.toml`

A `config.toml` needs the key `skills`. This is a complete one:

```toml
skills = ["git-archaeology", "use-a-worktree"]
```

These keys go at the top of the file, before any table:

| Key | Default | Meaning |
| --- | --- | --- |
| `skills` | none; the key is required | the shared skills to copy. Write `[]` for none |
| `source` | `"https://github.com/NireBryce/helen"` | the address of helen's repository. Change it to use a fork |
| `ref` | `"main"` | the branch or tag of helen that the first `sync` and `sync --update` copy from |

These tables list the workflows, templates, hooks, rules, checks and portals that you want:

| Table | Key with the list | Chapter |
| --- | --- | --- |
| `[actions]` | `workflows` | [Workflows](workflows.md) |
| `[templates]` | `files` | [Templates](templates.md) |
| `[hooks]` | `scripts` | [Hooks and rules](hooks-and-rules.md) |
| `[rules]` | `topics` | [Hooks and rules](hooks-and-rules.md) |
| `[checks]` | `names` | [Checks](checks.md) |
| `[portals]` | `agents` | [Portals of AGENTS.md](portals.md) |

The settings of one file go in a table with the name of that file, such as
`[hooks.git-guard]`. helen stops with an error if the file is not in the list.

The settings for the script of a skill go in a table with the name of the skill, such as
`[ship]`. [The skills](skills.md#settings) lists them. helen does not report a
misspelled table name, such as `[shipp]`, so check the name first if a setting has no
effect.

## Sources

Workflows, templates, hooks, rules and checks can come from helen, from another repository
on GitHub, or from files in your own repository. Choose with these keys in `[actions]`,
`[templates]`, `[hooks]`, `[rules]` or `[checks]`:

| Key | Default | Meaning |
| --- | --- | --- |
| `source` | `"helen"` | where to copy the files from, in one of the four forms below |
| `ref` | `"main"` | the branch or tag of the other repository. When `source` is `"helen"`, the `ref` at the top of `config.toml` is used |
| `trusted` | `[]` | repositories of other owners that you accept files from, as `owner/name` |

`[portals]` also has a table for each skill whose
[steps you change](portals.md#change-a-step-of-a-skill), `skill-steps`.

`[portals]` has no `ref` of its own. One portal can come from
[another repository](portals.md#take-a-portal-from-another-repository), and `trusted` is for
that. `[portals]` also has a
second list, [`skills`](portals.md#compile-a-skill-with-its-extension), and the table
[`extensions`](portals.md#compile-a-skill-with-its-extension). Its `source` is
`"helen"`, or [`"here"`](portals.md#share-portals-from-your-own-repository) in helen itself and
in a fork.

`[actions]` also has the key [`pins`](workflows.md#versions-of-actions).

### `source = "helen"`

With `source = "helen"`, helen copies its own files, which you can adapt with settings.

### `source = "here"`

`source = "here"` is for helen itself and for a fork. helen copies the files from
`managed-files/` of the same repository, with your settings. `check` fails when one of them
changed after the last sync. When each table has this source and the list `skills` is empty,
`sync` refuses, and you run `hooks sync` and so on.

### `source = "owner/name"`

With `source = "owner/name"`, helen copies the files of another repository on GitHub. It
adds a comment at the top of each copy and changes nothing else, and the files have no
settings. If the repository belongs to a different owner than yours does, add it to
`trusted`.

helen looks for the files in these folders of the other repository:

| Table | Folders | Copied to |
| --- | --- | --- |
| `[actions]` | `.github/workflows/` | the same path |
| `[templates]` | `.github/ISSUE_TEMPLATE/`, and the places where GitHub looks for a pull request template | the same path |
| `[hooks]` | `.agents/hooks/` and `.claude/hooks/`, with their entries in `.claude/settings.json` | the same path |
| `[rules]` | `.agents/rules/` and `.claude/rules/` | `.claude/rules/<repository>/` |
| `[checks]` | `.agents/checks/`, only the `.py` files | the same path |

In your list, write the file name without its ending. For all but workflows,
also write it in lower case, with `-` in place of `_` and `.`: `My_Guard.sh` becomes
`my-guard`. Two templates have fixed names: `issue-config` for `config.yml`, and
`pull-request` for the pull request template.

A workflow can be listed only if its name has just lower-case letters, digits and
hyphens.

### `source = "path/to/file.toml"`

When `source` is the path of a TOML file, helen copies the files of your own repository
that the TOML file lists. The path starts at the top of the repository. The TOML file has a
table with the same name as the key with the list, and gives the path of each file from the
folder of the TOML file:

```toml
[workflows]
weekly = "weekly.yml"

[pins."actions/checkout"]
commit = "3d3c42e5aac5ba805825da76410c181273ba90b1"
version = "v7.0.1"
```

One TOML file can have the tables `[workflows]`, `[files]`, `[scripts]`, `[topics]` and
`[names]`. The table `[pins]` gives the version of each action that the workflows use. The
listed files can have settings, which you declare with [setting
lines](../../wiki/internals/setting-lines.md). A template needs one of these lines,
`#: path: `, which says where the copy goes.
