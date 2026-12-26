# How it works

helen is a repository with files to share, and one script, `scripts/helen.py`, which copies
the ones you choose into another repository and checks the copies. Nothing runs in the
background, and nothing changes in your repository until you run a command there.

## Shared part and own part

```text
helen                                    your repository
-----                                    ---------------
plugins/<plugin>/skills/<name>/  ----->  .helen/skills/remote/<name>/         an exact copy
                                         .helen/skills/extensions/<name>.md   yours
                                         .helen/skills/local/<name>/          yours
actions/workflows/, templates/,  ----->  .github/, .agents/hooks/,            filled in from
hooks/, rules/                           .claude/rules/helen/                 your settings
```

- A **shared skill** is copied as it is. It has no line about any one repository.
- An **extension** holds what your repository adds to a shared skill. The first step of the
  skill tells the agent to read it, and to follow it where the two differ.
- A **local skill** is one that only your repository has. helen links it beside the shared
  ones and never changes it.
- A workflow, a template, a hook or a rule has no extension. It can have **settings**, which
  helen fills in when it writes the file.

Extensions and settings are read from the repository that is being changed. So they also
work when the agent was started in helen, and nothing was copied.

## The lock

`sync` records what it wrote in a **lock file**: the commit of helen, and a hash of each
file. That gives two things.

- **Nothing moves by itself.** The next `sync` takes the same commit again. Only `--update`
  moves to a newer one.
- **An edit is found.** `check` compares the files with the hashes. It needs neither the
  network nor a helen checkout, because the repository has a copy of `helen.py`.

Skills, workflows, templates, hooks and rules each have a lock file, and move on their own.
You can take the newest hooks and stay where you are with the skills. The copy of `helen.py`
moves with the skills.

## Where the files come from

The **source** of the skills is helen, on the branch `main`. The other kinds can also come
from another repository on GitHub, or from a list in a file of your own; each kind names its
source in its table. [The config folder](config.md#sources) has the forms.

A repository of another owner has to be named in `trusted` too. A workflow can read the
secrets of your repository, and a hook runs on your computer, so taking one from somebody
is a decision that helen leaves to you.

## Comparing before replacing

Skills are new files, so writing them loses nothing. A workflow or a hook often replaces
something that works, and other things rely on what it does. So for these kinds, `sync`
refuses when it would change a file that it did not write. `compare` then shows the
difference and prints a **key**, and `sync --seen <key>` goes on.

The key is made from the files that you have and from what would replace them. It fits only
the change that you were shown. `sync` also refuses to replace a file that the last commit
does not hold, so you can always get the old one back with git.

## What an agent does with it

An agent finds a skill by the links in `.agents/skills/`. Claude Code looks in
`.claude/skills`, which helen makes a link to that directory. The agent sees the name of
each skill and when to use it, and reads the whole file when a task fits.

The script of a skill does the steps that are the same every time, such as making a
worktree. It takes your repository as `--repo`, and reads its settings from the table with
the skill's name in `config.toml`. What needs judgment stays in the text.
