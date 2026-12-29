# Blocks of AGENTS.md

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

`helen.py blocks` compiles the `AGENTS.md` of your repository from blocks, which are passages
that each have a file of their own. A **shared block** comes from helen and holds in any
repository. A **local block** is yours. Agents read one complete file, and a correction to a
shared block reaches every repository that uses it.

## Write the file from blocks

List the blocks in `config.toml`, in the order that they have in `AGENTS.md`:

```toml
[blocks]
agents = ["about", "write-plainly"]
```

Write each local block to `.helen/blocks/local/<name>.md`, here `about.md`. `write-plainly` is
one of helen's. Then run `sync`:

```sh
python3 .helen/helen.py blocks sync
```

In the compiled `AGENTS.md`, two comments mark each block. The first one names the file to
edit:

```md
<!-- block:about source=".helen/blocks/local/about.md" -->

# My repository

Run `make test` before you commit.

<!-- /block:about -->
```

Do not edit `AGENTS.md` itself. `helen.py check` fails on an edit, and names the file to edit
instead. It also fails when a local block changed and nobody ran `blocks sync` afterwards.

If your repository has a `CLAUDE.md`, it has to be a link to `AGENTS.md`. helen refuses when
the two are separate files, because it writes only one of them.

The comments follow the [text portal
specification](https://github.com/NireBryce/text-portal/blob/main/SPEC.md), version 1. Other
programs that follow it, such as [factcheck](https://github.com/NireBryce/factcheck), can read
them. helen does not need factcheck.

## Change a rule of a shared block

A shared block consists of rules, and each rule has a name. `blocks list` prints the names in a
helen checkout. You can change a rule in these ways:

| To | Do this |
| --- | --- |
| replace a rule | write your text to `.helen/blocks/local/<block>.<rule>.md` |
| replace a whole block | write your text to `.helen/blocks/local/<block>.md` |
| add text behind a rule | write a local block, and list it in `after` |
| leave a rule out | list it in `drop` |

The keys `after` and `drop` go into the table of the block, next to its settings:

```toml
[blocks.write-plainly]
after = { dates = ["time-zones"] }
drop = ["variables"]
```

Here the text of `.helen/blocks/local/time-zones.md` comes behind the rule `dates`.

## Start with an existing file

helen can take over an `AGENTS.md` that you wrote by hand:

1. Put the markers of blocks around its passages, without a `source`. For a passage that says
   the same as a rule of helen's, use the name of that rule.
2. List the blocks in `config.toml`, and commit both files.
3. Run `blocks compare`. It prints the whole change, and each passage of the old file that the
   new one does not have.
4. Run `blocks sync --seen` with the key that `compare` printed. It writes the text between your
   markers to `.helen/blocks/local/`.

The skill [`sort-blocks`](../../plugins/agent-workflow/skills/sort-blocks/SKILL.md) has these
steps for an agent.

## When your text and helen's differ

helen prints a **finding** when it cannot tell which of two texts should stay. It keeps your
text and writes everything else. There are four cases:

- Your `AGENTS.md` had its own version of a rule before the first `sync`, and it is newer than
  helen's.
- Both versions changed on the same day.
- The day of one of them is unknown, for example in a shallow clone.
- helen changed a rule that you replaced or dropped.

If helen's version is newer than the one in your old file, `sync` takes helen's, and `compare`
says so before. The day of a text is that of the newest commit that changed its lines. A line
that somebody only wrapped differently counts as changed.

A finding names both files, the last change of each text, and the difference:

```text
REVIEW  write-plainly.dates: the text here is newer than helen's
  here    .helen/blocks/local/write-plainly.dates.md
          changed 2026-12-27 in 1a2b3c4 "docs: ask for the time zone"
  helen   blocks/write-plainly.md, rule dates
          changed 2026-12-20 in 5d6e7f8 "docs: shorten the rule"
```

`check` prints the open findings again, and does not fail because of them. Settle one with
`blocks decide <name> <choice>`:

| Choice | Meaning | What happens |
| --- | --- | --- |
| `take-helen` | helen's text is right | helen deletes your file. It has to be committed first |
| `to-helen` | your text is right in any repository | your text stays, and you open a pull request to helen |
| `local` | your text is true only in your repository | your text stays |
| `setting` | only a value differs, and you set it in `config.toml` | helen deletes your file |

A decision holds until one of the two texts changes.

## `write-plainly`

This block has rules for writing docs, comments, commit messages and issues, so that a reader
understands them without knowing their history. It is a section with the heading `Writing
plainly`, and has no settings. The heading and the first paragraph are the rule `intro`, so you
can replace them when your `AGENTS.md` has the rules under another heading.
