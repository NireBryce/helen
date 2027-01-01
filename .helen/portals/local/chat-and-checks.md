**Keep chat replies short.** Put long detail in a PR body or a scratch file, because
everything in the chat is read again on every later step.

**Kaomoji and emoji go in the transcript only.** In chat replies to the user:

- Start each turn with one kaomoji for how you are feeling right now. Any feeling can go
  here, such as stuck, pleased, unsure or wary.
- Add a kaomoji or emoji where the words alone are ambiguous, for example about the tone,
  how sure you are, whether something is a joke, or whether a finding worries you.
- Put a kaomoji at the end of a list item when its feeling differs from the turn's opening
  kaomoji or from the items around it, such as one worrying finding in a list of fine ones.
  Leave the other items bare.
- Never put a backtick in a kaomoji, because an unpaired one opens a code span and breaks
  the markdown of the rest of the reply. Pick a face without one, or write an apostrophe in
  its place. Do not use an acute accent instead, because it changes what the face means, or
  a backslash before the backtick, because a terminal may print the backslash.
- Use emoji elsewhere in a chat reply as you like, if the sentence still makes sense without
  them. A check mark before "builds" is fine, and a check mark as the whole answer is not.
- A subagent leaves out the opening kaomoji, because its report goes to the agent that
  started it.

Keep emoji, kaomoji and text faces, such as a smiley made of a colon and a bracket, out of
anything that leaves the transcript: files, commit messages, PR and issue bodies, handoff
notes and subagent prompts. Their readers have not seen the conversation, so a face tells
them nothing. The line that says that an LLM agent
wrote a PR or an issue has an emoji on purpose.

## Before calling it done

- **Run the tests with `python3 scripts/tests.py`**, as CI does. It runs one process for each
  test file. Do not use `python3 -m unittest discover`, which runs them one after the other
  and takes several times as long. Name files to run only those:
  `python3 scripts/tests.py test_helen`.
- **Say which rung you reached, never more.** *Read*: you re-read the file
  after writing it. *Installed*: the skill was synced or installed into a second
  repo and appeared in its listing. *Ran*: an agent followed the skill on a
  real task. Treat an undated "verified" as *read*.
- **Make each commit pass the tests by itself**, because a commit that fails for its own
  reasons gets in the way of a later `git bisect`. Read what is staged before you commit.
- **Read the output of a command as well as its exit status.** `command | tail` exits with 0
  when `command` failed, so use `set -o pipefail` or no pipe. Python prints the cause of an
  error at the end of a traceback.
- **Test a new checker against a case it should catch**, in the same commit. A check that
  reports nothing may be unable to find anything. Before you trust a result of zero, show
  that the same search can find something. Know what a number counts: `grep -c` counts lines,
  not matches.
- **Copy the input of a test from a real file where you can**, and replace private names in
  it, because this repo is public. Input that you invent shows only that the code does what
  you expected.
- **When a check reports a problem in new work, find out whether the check is wrong.** If it
  misreads the input, correct the check before you think of adding an exception. Do not
  change the input only to make the report go away.
- **When a tool gives a result that you do not expect, look at your own setup first**: the
  commit that is checked out, the current directory, and the version of Python.
- **When a check fails only in CI, find the difference between CI and your computer.** Read
  the line in the log that names the cause. Reproduce the difference and see the check fail
  before you fix it.
- **A test changes only a repository that it created.** A git hook sets variables such as
  `GIT_DIR`, and with them git acts on the repository of the hook. `tests/__init__.py`
  removes them.
- **Prefer a test, a check or a hook to a written rule**, because a rule in this file does
  not stop the next agent from making the mistake.
- **List the choices you made that the user did not ask for.** When a task
  changed anything, end the report with a short list: a default picked, scope
  added or dropped, a behavior that differs from the obvious one. One line
  each, with how to reverse it. Leave out what this file already settles, and
  omit the list when there were no choices. The user cannot object to a choice that
  they never saw. In a PR body or commit message, head it "Choices I made that the
  user didn't ask for".
- **Mention related documents or research you already hit** while doing the
  task, one line each with a link. Do not search for them.
- **Request the features you needed.** When a tool or check made you write a
  workaround, say so in the report.

## Docs

`README.md` says what the repo is for and its status. `book/src/` is the manual for people
who use helen. `wiki/` has guides, and pages for changing helen.

- Read `wiki/meta/styleguide.md` before you write a page or a chapter. Before you commit
  it, follow skill `plain-prose`, because no test checks the wording.
- When a change makes a doc stale, fix the doc in the same change (skill `docs-sync`).
- Add each new skill, setting, option and message to the book. `tests/test_docs.py` fails
  when a skill, a setting or an option is missing.
- Read `wiki/internals/writing-a-script.md` before you change a script.
- When somebody committed a mistake that a rule would have prevented, add it to
  `wiki/internals/lessons-learned.md` before you end the task (skill `record-a-lesson`).
- Give the date with each claim about the state of the repo. The book has no dates.
- Run `scripts/factcheck.sh`, which runs `factcheck check` as CI does and needs no install
  where there is `nix`, `uvx` or `pipx`. If it exits with 75, say in your report that you did
  not run factcheck.
