---
paths:
  - "**/*.sh"
  - "**/*.py"
  - "**/*.just"
  - "**/justfile"
  - "**/.justfile"
---
<!-- Written by `helen.py rules sync` from this repository's managed-files/rules/. Edit the
file there, and run that command: `helen.py check` fails on an edit here. -->

# Scripts, recipes and tests

- **Do not put Python inside a bash script.** Code in a `python3 -c` string gets no
  highlighting and no linter, and the quotes of two languages meet there. Write a `.py`
  file.
- **Name a variable for what it holds, never with one character.** `result`, `path`,
  `line`; `_` for a value that is ignored. This applies to loops, comprehensions, lambdas
  and `except ... as` too.
- **A pipe hides a failure.** `command | tail` succeeds when `command` fails. Use
  `set -o pipefail`, or write the output to a file and read the status on its own.
- **Test a new checker on a case that it should catch**, in the same commit, and run it on
  the real repository before it can fail CI. When it flags most of the files, what it
  looks for is wrong.
- **A test that commits in a temporary repository has to ignore the user's git config.**
  Set `GIT_CONFIG_GLOBAL` to `os.devnull` and `GIT_CONFIG_NOSYSTEM` to `1`. A config that
  signs commits would make the test wait for an approval.
