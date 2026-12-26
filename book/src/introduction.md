# Introduction

_An LLM (Claude, through Claude Code) wrote this book and the wiki. Mistakes can slip
through: where a page and the code disagree, the code is right._

helen shares files that coding agents use between repositories. A **skill** is one of them:
a `SKILL.md` file with the steps for one kind of task, which an agent loads when a task
matches it. helen holds one version of each skill, with the scripts that it runs, and keeps
a copy of the ones you choose in your repository. It does the same for GitHub Actions
workflows, the templates of pull requests and issues, and the hooks and rules of Claude
Code.

Without something like it, each repository gets its own copy of a skill by hand. A mistake
that is corrected in one stays in the others, and after a while nobody can tell which
differences are on purpose.

helen separates the two. The shared part comes from here and is not edited in your
repository. What is true only for your repository is in a file of its own beside it, so a
newer shared part never collides with it.

## Who this book is for

This book is for somebody who maintains a repository in which coding agents work, and wants
to use helen's files there. It assumes that you know git and a shell. You do not need to
know Python.

To change helen itself, start at the [wiki](../../wiki/00-INDEX.md).

## What the book covers

- [A walk-through](walkthrough.md) puts two skills into a small repository, step by step.
- [Sharing hooks, rules and templates](shared-files.md) does it for the other kinds of file.
- [How it works](how-it-works.md) explains the words that helen's output uses.

The chapters after those are for looking things up:

- [Setting up helen](setting-up.md): the ways to use the skills, what they need, and CI.
- [The config folder](config.md): each file in `.helen/`, and each key of `config.toml`.
- [Commands](commands.md): each command, its options, and what it changes.
- [The skills](skills.md): what each one is for, its scripts, and its settings.
- [Workflows](workflows.md), [Templates](templates.md) and [Hooks and
  rules](hooks-and-rules.md): what helen has of each, with the settings.
- [When helen refuses](troubleshooting.md): what each message means, and what to do.

## How this book is kept accurate

A test runs the commands in the first two chapters and compares what they print. Another
test fails when a skill, a setting or an option of a command is missing from the reference,
or when a quoted message is not in the code.
[Maintaining the docs](../../wiki/meta/00-INDEX.md) says how.

Links such as `../../wiki/00-INDEX.md` lead to files in the repository. They work on GitHub
and in a checkout.
