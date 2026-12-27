# Introduction

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

_An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

<!-- /block:llm-notice -->

Where a page and the code disagree, trust the code.

helen keeps files for coding agents in one repository, and copies the ones you choose
into yours. The main kind of file is the **skill**: a `SKILL.md` with the steps for one
type of task, which an agent loads when a task matches it. helen also has GitHub Actions
workflows, templates for pull requests and issues, hooks and rules for Claude Code, and
scripts that check a repository.

Without helen, people copy a skill into each repository by hand. A correction to one
copy does not reach the others, and somebody who compares two copies cannot tell an
intended difference from a missed correction.

With helen, the copy of a skill is identical in every repository. Each repository writes
what is true only there in a separate file, the **extension**, which the skill tells the
agent to read. Updating a skill replaces the copy and leaves the extension alone.

## Who this book is for

This book is for the maintainer of a repository in which coding agents work, who wants
to use helen's files there. It assumes that you know git and a shell. You do not need
Python, although the scripts are written in it.

To change helen itself, start at the [wiki](../../wiki/00-INDEX.md).

## What the book covers

- [A walk-through](walkthrough.md) copies two skills into a small repository, step by
  step.
- [Sharing hooks, rules and templates](shared-files.md) adds a hook, a rule and a
  template to another small repository.
- [How it works](how-it-works.md) defines the terms that helen's messages use.

The remaining chapters are the reference:

- [Setting up helen](setting-up.md) compares three ways to use the skills, and lists the
  programs they need. It also covers CI and updates.
- [The config folder](config.md) lists each file in `.helen/` and each key of
  `config.toml`.
- [Commands](commands.md) lists each command, its options, and the files it writes.
- [The skills](skills.md) lists each skill with its scripts and settings.
- [Workflows](workflows.md), [Templates](templates.md), [Hooks and
  rules](hooks-and-rules.md) and [Checks](checks.md) list helen's other files with their
  settings.
- [When helen refuses](troubleshooting.md) explains each message and says what to do.

## How this book is kept accurate

A test runs the commands in the first two chapters and compares their output with the
text. Another test fails when the reference leaves out a skill, a setting or a
command-line option, or quotes a message that is not in the code. [Maintaining the
docs](../../wiki/meta/00-INDEX.md) describes both tests.

Links that start with `../../` lead to files in helen's repository. They work on GitHub
and in a checkout.
