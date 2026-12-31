# Plugins

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

The folders here are helen's plugins for Claude Code. The skills themselves are in
[`.agents/skills/`](../.agents/skills/), so edit them there. Each
`plugins/<plugin>/skills/<name>` is a link to one of those skills.

When somebody installs a plugin, Claude Code copies the skills that the links lead to into
the installed plugin. [`.claude-plugin/marketplace.json`](../.claude-plugin/marketplace.json)
lists the plugins.

To put a skill in a plugin, run this from the top of the repository:

```sh
ln -s ../../../.agents/skills/<name> plugins/<plugin>/skills/<name>
```

Keep the link relative, as written, because an absolute path leads nowhere on another
computer. [Add a skill](../wiki/internals/adding-a-skill.md) has the other files to change,
and how to add a plugin.
