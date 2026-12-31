# Contributing to helen

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

This page is for somebody who wants to change helen and is not its maintainer. It says how to
send a change, and what happens to it afterwards.

## Send a change

1. Fork the repository, and start a branch from `experimental`. `main` takes only what was
   tried on `experimental`.
2. Make the change, with a test that fails without it. Run the tests with `python3
   scripts/tests.py`. [Developing helen](wiki/internals/developing.md) says more about them and
   what CI runs, and [`AGENTS.md`](AGENTS.md) has the rules for every change.
3. If you changed a file that helen shares, such as a skill, run `python3 scripts/stamp.py
   update`.
4. If you change `AGENTS.md`, edit the files in `.helen/portals/local/` or
   `managed-files/portals/` that it is compiled from, and run
   `python3 scripts/helen.py portals sync`.
5. Open a pull request to `experimental`. Say what was wrong or missing, what you changed, and
   how you tested it. If an agent wrote the change, say so in the first line.
6. Leave "Allow edits from maintainers" on. The maintainer can then add a fix to your branch,
   and you do not have to make it.

helen is public, so keep host names, account names, addresses and secrets out of your change.

## What happens next

- **CI may wait.** GitHub can hold the checks of a pull request from a fork until the
  maintainer has read the code and approved them.
- **The maintainer adds small fixes.** They are separate commits on top of yours. The
  maintainer requests a change from you when only you can make it.
- **You stay the author of your commits.** The maintainer merges with a merge commit, which
  leaves your commits as you wrote them. [Merging a contribution with
  credit](wiki/guides/merging-a-contribution.md) explains how.

GitHub links a commit to your account by the email address in the commit. Use an address that
you added to your GitHub account, such as the `noreply` address that GitHub gives you.
