# Portals of AGENTS.md

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

`helen.py portals` compiles the `AGENTS.md` of your repository from portals, which are passages
that each have a file of their own. A **shared portal** comes from helen and holds in any
repository. A **local portal** is yours. Agents read one complete file, and a correction to a
shared portal reaches every repository that uses it.

## Write the file from portals

List the portals in `config.toml`, in the order that they have in `AGENTS.md`:

```toml
[portals]
agents = ["about", "write-plainly"]
```

Write each local portal to `.helen/portals/local/<name>.md`, here `about.md`. `write-plainly` is
one of helen's. Then run `sync`:

```sh
python3 .helen/helen.py portals sync
```

In the compiled `AGENTS.md`, two comments mark each portal. The first one names the file to
edit:

```md
<!-- block:about source=".helen/portals/local/about.md" -->

# My repository

Run `make test` before you commit.

<!-- /block:about -->
```

Do not edit `AGENTS.md` itself. `helen.py check` fails on an edit, and names the file to edit
instead. It also fails when a local portal changed and nobody ran `portals sync` afterwards.

If your repository has a `CLAUDE.md`, it has to be a link to `AGENTS.md`. helen refuses when
the two are separate files, because it writes only one of them.

The word in the comments is `block`, and not `portal`. The comments follow the [text portal
specification](https://github.com/NireBryce/text-portal/blob/main/SPEC.md), version 1. Other
programs that follow it, such as [factcheck](https://github.com/NireBryce/factcheck), can read
them. helen does not need factcheck.

## Change a rule of a shared portal

A shared portal consists of rules, and each rule has a name. `portals list` prints the names in a
helen checkout. You can change a rule in these ways:

| To | Do this |
| --- | --- |
| replace a rule | write your text to `.helen/portals/local/<portal>.<rule>.md` |
| replace a whole portal | write your text to `.helen/portals/local/<portal>.md` |
| add text behind a rule | write a local portal, and list it in `after` |
| leave a rule out | list it in `drop` |

The keys `after` and `drop` go into the table of the portal, next to its settings:

```toml
[portals.write-plainly]
after = { dates = ["time-zones"] }
drop = ["variables"]
```

Here the text of `.helen/portals/local/time-zones.md` comes behind the rule `dates`.

## Start with an existing file

helen can take over an `AGENTS.md` that you wrote by hand:

1. Put the markers of portals around its passages, without a `source`. For a passage that says
   the same as a rule of helen's, use the name of that rule.
2. List the portals in `config.toml`, and commit both files.
3. Run `portals compare`. It prints the whole change, and each passage of the old file that the
   new one does not have.
4. Run `portals sync --seen` with the key that `compare` printed. It writes the text between your
   markers to `.helen/portals/local/`.

The skill [`sort-portals`](../../.agents/skills/sort-portals/SKILL.md) has these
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
that somebody only wrapped differently counts as changed. Two texts that differ only in their
wrapping are the same text, and a new wrapping opens no finding and ends no decision.

A finding names both files, the last change of each text, and the difference:

```text
REVIEW  write-plainly.dates: the text here is newer than helen's
  here    .helen/portals/local/write-plainly.dates.md
          changed 2026-12-27 in 1a2b3c4 "docs: ask for the time zone"
  helen   managed-files/portals/write-plainly.md, rule dates
          changed 2026-12-20 in 5d6e7f8 "docs: shorten the rule"
```

helen keeps its own text of each rule that you replace or drop in `portals/base/`. That is the
**base**: the text that your version and helen's changed from. A finding shows how helen's text
differs from it. When your local portal still has the lines of the base, you changed nothing, so
`sync` deletes your file and takes helen's new text without a finding. A local portal therefore
cannot hold an older text of helen's in place.

helen also needs no finding when your local portal is the base with whole paragraphs before or
after it, such as one more list item. `sync` writes helen's new text into your file, keeps your
paragraphs, and records the rule as **carried**. It never puts a paragraph between two of
helen's. A change inside helen's text, an indented line under it, or a paragraph that helen's
new text has too still gives a finding.

In the first `sync` there is no base yet, and helen
compares the days.

`check` prints the open findings again, and does not fail because of them. Settle one with
`portals decide <name> <choice>`:

| Choice | Meaning | What happens |
| --- | --- | --- |
| `take-helen` | helen's text is right | helen deletes your file. It has to be committed first |
| `to-helen` | your text is right in any repository | your text stays, and you open a pull request to helen |
| `local` | your text is true only in your repository | your text stays |
| `setting` | only a value differs, and you set it in `config.toml` | helen deletes your file |

A decision holds until one of the two texts changes.

## Take a portal from another repository

A portal can come from a repository that is not helen, such as one that your organization shares.
Give the portal its own `source`:

```toml
[portals]
agents = ["about", "write-plainly", "team"]
trusted = ["example/portals"]

[portals.team]
source = "example/portals"
ref = "main"
```

That repository has `portals/team.md`, or `managed-files/portals/team.md`, with its rules marked
as helen's are. `sync` copies it to `portals/shared/`, and the lock file names its commit. You
replace and drop its rules, and get findings and decisions, as for helen's. `portals sync
--update` moves to its newest commit. An owner other than that of your repository has to be in
`trusted`, because an agent reads that text.

## Compile a skill with its extension

An agent can skip the step of a skill that tells it to read your
[extension](how-it-works.md#shared-files-and-your-own-files). helen can put the extension into
the skill instead:

```toml
skills = ["boyscouting", "ship"]

[portals]
skills = ["boyscouting"]
```

`portals sync` writes the skill to `.helen/skills/compiled/boyscouting/`, with the text of
`.helen/skills/extensions/boyscouting.md` as its last section, and links that one into
`.agents/skills/`. `ship` stays an unchanged copy. Edit the extension as before, and run
`portals sync` afterwards: `check` fails until you do.

You can compile several files into one skill, for example one that your organization shares
and one of this repository:

```toml
[portals]
skills = ["boyscouting"]
extensions = { boyscouting = ["org.md", "boyscouting.md"] }
```

The files are in `skills/extensions/`, and go into the skill in the order of the list. A file
that is missing is left out. Only a compiled skill has all of them: an agent that works from
another repository reads `skills/extensions/boyscouting.md` there.

An agent can also use the compiled skill for work on another repository. The skill names your
repository, and tells the agent to read the extension of the other one there. The name comes from
the remote `origin`, and the lock file keeps it. After you rename the repository, run
`portals sync --force`.

The key `skills` is optional, and so is `agents`. The skill has to be in the list `skills` at the
top of the file, and it needs an extension. helen refuses a skill that does not mark the
step that reads it. `boyscouting` and `ship` do.

The compiled skill is in another folder than the extension, so `portals sync` changes the relative
links of the extension. It changes `[text](path)` on one line, and `[label]: path` on a line of
its own. It leaves other forms as they are, such as a link over two lines, `[label]: path` in a
list or a quote, and HTML, so do not use a relative path in those. It changes no block of code
between fences, and no code between backticks on one line. Put an example of a link in one of
these, because it also changes a link in code that is only indented.

## Change a step of a skill

In a compiled skill, you can also replace, leave out or add to a **step**, which is an item of
a numbered list. The skill has to be in `skills` of `[portals]`, and needs no extension for
this. To replace step 4 of `ship`, write your text to `portals/skill-steps/ship/4.md`, without
the number. The keys `drop` and `after` are in a table of the skill:

```toml
[portals]
skills = ["ship"]

[portals.skill-steps.ship]
drop = [6]                      # leave step 6 out
after = { 2 = ["run-e2e"] }     # portals/skill-steps/ship/run-e2e.md, behind step 2
```

The other steps keep their numbers, so that a reference to a step still finds it. When helen
changes a step that you replaced or dropped, you get a [finding](#when-your-text-and-helens-differ),
as for a rule. Its name is `ship.step-4`.

helen can also insert, move or remove steps, and then a number of yours means another step.
`sync` remembers the steps of the skill at the last sync. When a number that you use had
another step then, `sync` writes nothing and says where that step is now. Change your files
and numbers to those that the skill has now, then run `portals sync --renamed` with the same options. Run it too
when your numbers are already right, because helen cannot tell whether you wrote a number
before or after the skill changed. What you decided about a step stays with that step.

The compiled skill tells an agent that works on another repository to read the unchanged copy
in `skills/remote/`, so your steps apply only to your repository. When two lists of a skill have the
same number, name the step by the list and the number: `2-4.md`, or `"2-4"` in `drop` and
`after`, is step 4 of the second list. A list begins where the numbers start again.
Run `portals sync` after you add such a file, before you take an update, so that `sync` knows
which step you meant. A block of code is part of a step only when it
is indented under it.

## When helen moves a rule

helen can give a rule another name, and use the old name for something else. Your decision
follows the text of the rule. When a name that you use now means another text, `sync` writes
nothing and says where your text is. Rename your file, then run `portals sync --renamed` with the options of the run that
said so, such as `--update`. Run it too when you want your file to stay where it is.

## Share portals from your own repository

helen compiles its own `AGENTS.md` too, and a fork of helen can do the same:

```toml
[portals]
source = "here"
agents = ["guide", "write-plainly"]
```

With `source = "here"`, the shared portals are the files in `managed-files/portals/` of the same
repository, or in `portals/` at the top when it does not have that folder. `sync` makes no copies
of them, and the lock file names no commit, because it cannot name the one that it is in. `check`
fails when a shared portal changed and nobody ran `portals sync` afterwards. The default is `source = "helen"`. When the repository never
took anything from helen, `sync` refuses, and you run `portals sync`.

## The model

`portals` works like a small build system that has a two-way merge. The table maps each part of
it to a command or a file:

| In a build system or a merge | In helen |
| --- | --- |
| source files | the shared portals, your local portals in `portals/local/`, and your extensions in `skills/extensions/` |
| what the build makes | `AGENTS.md`, and the skills in `skills/compiled/` |
| the build | `portals sync` |
| the record of the build | `portals-lock.json`: the commit, the settings, a hash of each text, and your decisions |
| the check for stale output | `check`: `changed since the last sync` |
| the check for edits to the output | `check`: `edited: AGENTS.md`, with the file to edit |
| a preview of the build | `portals compare` |
| a merge conflict | a [finding](#when-your-text-and-helens-differ) |
| the resolution of a conflict | `portals decide`, which the lock file records |

For example, `check` reads the record of the last build and compares it with the source files
and with `AGENTS.md`. When helen rewords a rule that you replaced, both sides of the merge
changed, so `sync` prints a finding. A decision holds until one side changes again.

The comparison with a build system and a merge stops in these places:

- **A rule is the smallest unit of a merge.** A program cannot merge two versions of a
  sentence, so a person chooses between them.
- **The merge of a rule has two parties**, your repository and the one that the portal is from.
- **The order of the portals is the list `agents`.** helen does not work it out.
- **helen does not read the meaning of a text.** The checks compare text.

## `write-plainly`

This portal has rules for writing docs, comments, commit messages and issues, so that a reader
understands them without knowing their history. It is a section with the heading `Writing
plainly`, and has no settings. The heading and the first paragraph are the rule `intro`, so you
can replace them when your `AGENTS.md` has the rules under another heading.
