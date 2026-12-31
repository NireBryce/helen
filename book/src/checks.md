# Checks

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

A **check** is a script that fails when something in your repository breaks a rule. helen
writes the checks that you list into `.agents/checks/`:

```toml
[checks]
names = ["no-faces", "short-names"]

[checks.short-names]
exclude = ["vendor/"]
```

```sh
python3 .helen/helen.py checks sync
```

helen does not run them. Add each one to your CI, to a git hook, or to the command that
runs your other checks:

```sh
python3 .agents/checks/no_faces.py
python3 .agents/checks/short_names.py check
```

The checks need git and Python 3.11 or newer, and nothing else. The text at the top of
each script lists its commands and its exit statuses.

If a file elsewhere in your repository has the same name as a check, `checks compare` and
`checks sync` print its path, because it can be an older copy of the check.

## `no-faces`

`no_faces.py` fails when a kaomoji or a text face, such as a smiley made of a colon and a
bracket, is in a file that git tracks. An agent can use one in a chat. Somebody who reads a
file has not seen the conversation, so the face tells them nothing. The check does not
report emoji.

`no_faces.py message <file>` checks a commit message, or the text of a pull request. Call it
from the git hook `commit-msg` to refuse such a commit.

To allow a face, write `no-faces: allow` in its line. The check has no settings.

## `portal-refs`

`portal_refs.py` fails when a Markdown file points at a part of `AGENTS.md` that is gone. A new
version of a [portal](portals.md), or `drop` in `config.toml`, can remove a heading or a rule
that another file names. The check finds two forms:

- a link to a heading that `AGENTS.md` or `CLAUDE.md` does not have, such as
  `[the rules](AGENTS.md#hard-rules)`
- the full name of a dropped rule in backticks, such as `write-plainly.dates`

| Setting | Default | Meaning |
| --- | --- | --- |
| `exclude` | `[]` | the check does not read files whose path starts with one of these |

To allow a line, write `portal-refs: allow` in it.

## `short-names`

`short_names.py check` fails when a Python file gets a new variable, parameter, function,
class, `match` pattern or `import ... as` name of one letter. `_` is allowed. To allow
another name, write `# short-name: ok` at the end of its line.

If your code has such names already, run `short_names.py update` once. It writes a
**baseline**, a file with the number of these names in each Python file. `check` then fails
when a Python file has more of them than the baseline says. It also fails when a file has
fewer, for example after you rename some. Run `update` again to write the smaller number.

`check` also fails when it cannot read a Python file, for example because of a syntax error.
Correct the file, or add it to `exclude`.

| Setting | Default | Meaning |
| --- | --- | --- |
| `baseline` | `".agents/short-names-baseline.json"` | the file with the numbers |
| `exclude` | `[]` | the check does not read files whose path starts with one of these, such as `["vendor/"]` |

## `skill-stamps`

`skill_stamps.py` keeps two lines at the end of each skill, the version and the day of the
last change:

```text
_Version: 3_
_Last modified: 2026-12-27_
```

With them, you can see which of two copies of a skill is newer, and `helen.py add` can
refuse to replace a skill of yours that is newer than helen's.

```sh
python3 .agents/checks/skill_stamps.py update --base origin/main    # before you commit
python3 .agents/checks/skill_stamps.py check --base origin/main     # in CI
```

`update` adds one to the version of each skill that differs from the branch you started
from, and sets the date. A change to any file in the folder of the skill counts. You can run
`update` again after more changes on the same branch: it raises each version only once for
each branch. A skill without the lines gets version 1, and the day of its last commit.

The check fails when a skill changed and its version did not, when the lines are missing,
and when a date does not exist or is more than a day in the future. It reads the skills in
`.agents/skills` that are not links, so it leaves out the copies from helen.

| Option | Default | Meaning |
| --- | --- | --- |
| `--base REF` | `origin/HEAD` | the branch that your work goes to. Many clones do not have `origin/HEAD`, so give it. In a pull request on GitHub Actions, the check always takes the branch that the pull request goes to |
| `--folder DIR` | `.agents/skills` | where the skills are. Use it several times for several folders. A folder that does not exist is an error |

In CI, set `fetch-depth: 0` for `actions/checkout`, so that the checkout has the commit to
compare with. Without that commit, the check fails and says so. The check has no settings in
`config.toml`.

## `step-refs`

`step_refs.py` fails when a Markdown file refers to a step that the skill does not have.
Such a reference becomes wrong when somebody changes the steps of the skill. You can easily
miss this for a skill from helen, because its steps change in another repository. Run the
check after each `sync`.

The check looks for the name of a skill in backticks with a step before or after it, as in
`ship` step 4 or step 4 of `ship`. In an extension, a step without a name is a step of the
skill that the file extends. If you add words in quotes, as in `ship` step 4 "push", they
have to be in the text of the step. With them, the check can also report a number that
belongs to a different step after a change.

| Setting | Default | Meaning |
| --- | --- | --- |
| `exclude` | `[]` | the check does not read files whose path starts with one of these |

To allow a reference, write `step-refs: allow` in its line.

## `trailers`

`check_trailers.py <range>` fails when the trailer for Claude has the name of a model or an
email, such as `Co-Authored-By: Claude <model> <user@example.com>`. It accepts only
`Co-Authored-By: Claude`, because an agent cannot find out which model runs it. It does not
check the trailers of people and of other agents. A person whose first name is Claude needs
a last name and an email address in the trailer.

In CI, give it the commits of the pull request, and check out the history:

```yaml
- uses: actions/checkout@<commit>
  with:
    fetch-depth: 0
- run: python3 .agents/checks/check_trailers.py HEAD^1..HEAD^2
```

The range works for the event `pull_request`, where GitHub checks out a merge commit. The
check has no settings.
