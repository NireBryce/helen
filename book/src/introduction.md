# Introduction

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

helen is a collection of files for repositories in which coding agents work. You choose
the files that you want, and helen's script copies them into your repository. Later, the
same script updates the copies, and checks that nobody edited them.

Most of the files are **skills**. A skill is a folder with a file `SKILL.md`, which has the
steps for one type of task, such as investigating a bug. An agent reads the file when its
task matches the skill's description. The [Agent Skills
specification](https://agentskills.io/specification) defines the format of a `SKILL.md`, and
several coding agents support it. [Claude Code's
documentation](https://code.claude.com/docs/en/skills) explains how Claude Code finds and
uses skills.

helen also has:

- [workflows](workflows.md) for GitHub Actions;
- [templates](templates.md) for pull requests and issues;
- [hooks and rules](hooks-and-rules.md) for Claude Code;
- [checks](checks.md), which are scripts that report problems in a repository;
- [portals](portals.md), which are passages of an `AGENTS.md` that several repositories share.

## The problem that helen solves

Many people copy a skill into each of their repositories by hand, and then edit the copies.
A correction to one copy does not reach the others. When two copies differ, nobody can tell
whether the difference is intended or a correction is missing.

helen separates the two kinds of text:

- **The shared skill** is the same in every repository. You do not edit it.
- **The extension** is a file that you write. It has what is true only for your repository,
  such as the command that runs your tests, or how you name branches. The shared skill
  tells the agent to read it.

An update replaces the shared skill and does not change your extension.

## Who this book is for

This book is for people who maintain a repository in which coding agents work, and who want
to use helen's files there. You need to know git and a shell. You do not need to know
Python, although helen's scripts are written in it.

To change helen itself, read the [wiki](../../wiki/00-INDEX.md) instead.

## Where to start

Read these chapters in order if helen is new to you:

1. [A walk-through](walkthrough.md) copies two skills into a small repository, step by step.
2. [Sharing hooks, rules and templates](shared-files.md) adds a hook, a rule and a template
   to another small repository.
3. [How it works](how-it-works.md) explains the terms that helen's messages use.

The other chapters are a reference. Open the one that answers your question:

| Question | Chapter |
| --- | --- |
| What do I have to install, and which way of using the skills fits me? | [Setting up helen](setting-up.md) |
| How do I run the check in CI, update the copies, or stop using helen? | [Setting up helen](setting-up.md) |
| What does a file in `.helen/` or a key in `config.toml` mean? | [The config folder](config.md) |
| What does a command do, and which options does it have? | [Commands](commands.md) |
| Which skills are there, and which settings do they have? | [The skills](skills.md) |
| Which other files are there, and which settings do they have? | [Workflows](workflows.md), [Templates](templates.md), [Hooks and rules](hooks-and-rules.md), [Checks](checks.md), [Portals of AGENTS.md](portals.md) |
| What does this message mean, and what do I do about it? | [When helen refuses](troubleshooting.md) |

## How far to trust this book

Where a chapter and the code disagree, trust the code. Tests find some of the differences:

- One test runs the commands in the first two chapters, and compares their output with the
  text.
- Another test fails when the reference leaves out a skill, a setting or a command-line
  option, or quotes a message that is not in the code.

[Maintaining the docs](../../wiki/meta/00-INDEX.md) describes both tests.

Links that start with `../../` lead to files in helen's repository. They work on GitHub
and in a checkout.
