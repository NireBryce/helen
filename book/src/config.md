# The config folder

A repository that uses helen has one folder for it, `.helen/` or `.agents/.helen/`,
whichever it prefers. A repository with both gets an error.

## The files in it

| Path in the folder | Written by | Holds |
| --- | --- | --- |
| `config.toml` | you | what to copy, and the settings |
| `skills/extensions/<name>.md` | you | what this repository adds to the shared skill `<name>` |
| `skills/local/<name>/` | you | a skill that only this repository has |
| `skills/remote/<name>/` | `sync` | an exact copy of a shared skill |
| `helen.py` | `sync` | a copy of the tool, so that the repository can check itself |
| `lock.json` | `sync` | the commit of helen that the skills came from, and a hash of each file |
| `actions-lock.json` | `actions sync` | the same for the workflows, with the versions of the actions |
| `templates-lock.json` | `templates sync` | the same for the templates |
| `hooks-lock.json` | `hooks sync` | the same for the hooks, with when each one runs |
| `rules-lock.json` | `rules sync` | the same for the rules |

Commit all of them. An edit to a file that `sync` wrote makes `check` fail.

## `config.toml`

Only `skills` is required:

```toml
skills = ["git-archaeology", "use-a-worktree"]
```

At the top of the file:

| Key | Default | Meaning |
| --- | --- | --- |
| `skills` | none; it has to be there | the shared skills to copy. `[]` is fine |
| `source` | `"https://github.com/NireBryce/helen"` | the git repository that is helen. Change it to use a fork |
| `ref` | `"main"` | the branch or tag that the first `sync` and `--update` take |

Then come tables. A table for a kind of file says which ones helen writes:

| Table | Its list | Described in |
| --- | --- | --- |
| `[actions]` | `workflows` | [Workflows](workflows.md) |
| `[templates]` | `files` | [Templates](templates.md) |
| `[hooks]` | `scripts` | [Hooks and rules](hooks-and-rules.md) |
| `[rules]` | `topics` | [Hooks and rules](hooks-and-rules.md) |

Each file in such a list can have a table of its own for its settings, such as
`[hooks.git-guard]`. A table for one that is not in the list is an error.

Every other table is for the script of a skill, and has the name of the skill, such as
`[ship]`. [The skills](skills.md#settings) has them. `helen.py check` does not know those
names, so it says nothing about a table with a misspelled one. When a setting has no effect,
compare the name first.

## Sources

`[actions]`, `[templates]`, `[hooks]` and `[rules]` take the same keys for where their files
come from:

| Key | Default | Meaning |
| --- | --- | --- |
| `source` | `"helen"` | one of the three forms below |
| `ref` | `"main"` | the branch or tag of another repository. For `"helen"`, the `ref` at the top counts |
| `trusted` | `[]` | repositories of other owners that you accept, as `owner/name` |

`[actions]` also has [`pins`](workflows.md#versions-of-actions).

**`source = "helen"`** takes them from helen, with the settings that helen's files have.

**`source = "owner/name"`** takes them from another repository on GitHub, exactly as they
are there and without settings. The name of a file in the list is its name in that
repository without the ending, in lower case, with `-` for `_` and `.`. A workflow keeps its
name as it is, so one with a capital letter or `_` in its name cannot be listed. helen looks for them here:

| Kind | Where it looks in the other repository |
| --- | --- |
| workflows | `.github/workflows/` |
| templates | `.github/ISSUE_TEMPLATE/`, with `issue-config` for `config.yml`, and the template of pull requests as `pull-request` |
| hooks | `.agents/hooks/` and `.claude/hooks/`, with the entries of `.claude/settings.json` |
| rules | `.agents/rules/` and `.claude/rules/`. They go into `.claude/rules/<name of the repository>/` |

When the owner is not the owner of your repository's `origin`, `source` has to be in
`trusted` too.

**`source = "path/to/file.toml"`** takes them from a file in your own repository, which
lists them. It has a table with the name of the kind's list, with a path for each name, from
the directory of that file:

```toml
[workflows]
weekly = "weekly.yml"

[pins."actions/checkout"]
commit = "3d3c42e5aac5ba805825da76410c181273ba90b1"
version = "v7.0.1"
```

One file can have `[workflows]`, `[files]`, `[scripts]` and `[topics]`. `[pins]` is for
workflows. The files can use the same [setting lines](../../wiki/internals/setting-lines.md)
as helen's own.
