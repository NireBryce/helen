# Checks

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

The checks need git and Python 3.11, and nothing else. The text at the top of each script
lists its commands and its exit statuses.

If a file elsewhere in your repository has the name of a check, `checks compare` and
`checks sync` name it, because it can be an older copy.

## `no-faces`

`no_faces.py` fails when a kaomoji or a text face, such as a smiley made of a colon and a
bracket, is in a file that git tracks. An agent can use one in a chat. In a file, a reader
does not have the conversation, and the face says nothing. The check does not report emoji.

`no_faces.py message <file>` checks a commit message, or the text of a pull request. Call it
from the git hook `commit-msg` to refuse such a commit.

To allow a face, write `no-faces: allow` in its line. The check has no settings.

## `short-names`

`short_names.py check` fails when a Python file gets a new variable, parameter, function or
class whose name is one letter. `_` is allowed. To allow another name, write
`# short-name: ok` at the end of its line.

If your code has such names already, run `short_names.py update` once. It writes a
**baseline**: the number of these names in each file. The number of a file can then only
become smaller. After you rename some of them, run `update` again.

| Setting | Default | Meaning |
| --- | --- | --- |
| `baseline` | `".agents/short-names-baseline.json"` | the file with the numbers |
| `exclude` | `[]` | the check does not read files whose path starts with one of these, such as `["vendor/"]` |

## `trailers`

`check_trailers.py <range>` fails when a commit has a trailer with the name of a model or an
email, such as `Co-Authored-By: Claude <model> <user@example.com>`. It accepts only `Co-Authored-By: Claude`, because an
agent cannot find out which model runs it. It does not check the trailers of people and of
other agents.

In CI, give it the commits of the pull request, and check out the history:

```yaml
- uses: actions/checkout@<commit>
  with:
    fetch-depth: 0
- run: python3 .agents/checks/check_trailers.py HEAD^1..HEAD^2
```

The range works for the event `pull_request`, where GitHub checks out a merge commit. The
check has no settings.
