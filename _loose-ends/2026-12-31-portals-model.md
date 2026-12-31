# Portals: name the build-and-merge model, then finish it

_Last modified: 2026-12-31_

An LLM agent wrote this plan for the maintainer. It follows
[#84](https://github.com/NireBryce/helen/issues/84), which added the compiler of `AGENTS.md`
and of skills from portals. Where this plan disagrees with the code, follow the code.

Delete this file when the pull requests of the plan have landed, or when the maintainer drops
the plan.

## Summary

The portals compiler already works like a small build system with a two-way merge. It compiles
`AGENTS.md` (and a skill with its extension) from source files, records what it built in a lock
file, reports a stale or hand-edited artifact through `check`, and settles concurrent changes
with findings and recorded decisions. The code and the docs present these features one by one.
The model that holds them together is nowhere stated.

This plan proposes two things:

1. **Name the model in the docs.** Every command, message and term of `portals` then has a
   place that a reader can predict. The docs become easier to understand without a change to
   the code.
2. **Make the code match the model.** Nine changes, in three groups: five to the merge, three
   to the build, and one that admits sources other than helen.

## Background: how portals works now

- Portals are marked passages, by the text-portal specification v1. A rule is a nested portal
  (`write-plainly.dates` inside `write-plainly`). `portals_in()` (`scripts/helen.py:2197`)
  parses them, fence-aware, with the error codes of the specification.
- `Portals.compiled()` (`scripts/helen.py:2425`) writes `AGENTS.md` from the shared portals of
  `portals/` and the local portals of `.helen/portals/local/`, with the order and the
  replace/drop/after changes from `[portals]` in `config.toml`. Unchanged rules carry no
  markers in the output.
- `portals-lock.json` records the commit of helen, the config, the digests of the local and
  shared portal files, and, for each rule that this repository replaces or drops, the digest of
  both texts, the open reason, and the decision (`judged()`, `scripts/helen.py:2778`).
- `portals check` fails when a portal file changed since the last sync, or when `AGENTS.md`
  was edited by hand. In the second case it names the file to edit
  (`ManagedPortals.edited()`, `scripts/helen.py:2636`).
- When the first `portals sync` takes over an `AGENTS.md` that helen did not write, or when
  helen changes a rule that this repository replaced, the two texts are dated with
  `passage_day()` (`scripts/helen.py:2723`), which asks `git blame`. The newer text wins; on a
  tie, or when a day is unknown, helen keeps the text here and opens a finding. A finding is a
  `REVIEW` block with both files, both days, a diff, and four choices
  (`finding()`, `scripts/helen.py:2751`). `portals decide <name> <choice>` settles it and
  records the choice.
- `compiled_skill()` (`scripts/helen.py:2439`) writes a copy of a shared skill with the
  extension of the repository at its end, to `.helen/skills/compiled/<name>/`, and links it
  into `.agents/skills/`. As of 2026-12-29, only `boyscouting` marks the step that lets a
  skill be compiled.

## The model

| The model | helen |
| --- | --- |
| source files | shared portals in `portals/`, local portals in `.helen/portals/local/`, extensions in `.helen/skills/extensions/` |
| the artifact | `AGENTS.md`, and `.helen/skills/compiled/<name>/` |
| the build | `portals sync` |
| the build record | `portals-lock.json`: commit, config, digests, decisions |
| staleness check | `portals check`: "changed since the last sync" |
| edit-of-the-artifact check | `check`: "edited: AGENTS.md; edit <file>" |
| preview | `portals compare`: the whole change, and the passages that the new file does not have |
| conflict | a finding (`REVIEW`) |
| resolution, recorded | `portals decide`, and `decision` in the lock |
| a resolution holds until a side changes | `judged()` re-opens a finding when a digest changes |

A reader who knows build systems and git can predict most of the behavior from the table. What
does `check` do? It reads the build record and compares it with the sources and the artifact,
as `make` does, and it also refuses an artifact that a hand changed. What happens when helen
rewords a rule that this repository replaced? Both sides changed, so a finding opens, as a
merge conflict does.

### Where the model stops

The docs must state the limits with the model, because the model overclaims in four places:

- **A rule is the smallest unit.** Prose has no structure below a rule that a program can
  merge on, so a person settles what a merge engine would. The four choices of `decide` are
  typed for that reason.
- **There are two parties**: helen and one repository. (The last change of this plan admits
  more.)
- **The order of portals is a list** in `config.toml`, not a graph.
- **No compiler reads the meaning of a sentence.** The checks read the shape of the text, and
  the tool `factcheck` reads the facts of the docs against the repository.

## What the model does for the docs

The book teaches portals as five tasks (write the file, change a rule, start with an existing
file, when texts differ, compile a skill). `commands.md` lists the flags. `troubleshooting.md`
lists the messages. Each is correct alone, and a reader assembles the model from them. Stating
the model once buys four things:

1. **A page to link instead of a fact to repeat.** The wiki already links instead of
   repeating; the model gives portals the page that the rule needs.
2. **Predictable messages.** Every message of `portals` belongs to a model event: stale
   sources, an edited artifact, or a conflict. `troubleshooting.md` can group its entries by
   event, and a reader who understands the event understands the message before reading it.
3. **Terms with definitions.** "Finding", "compiled skill" and (with the change below) "base"
   go into `wiki/concepts/`, in the entry shape that page requires, within the word limit of
   `recent.md`. `sort-portals` and the book link to them.
4. **Docs that a test holds in place.** The model page names commands, settings and messages.
   `tests/test_docs.py` fails when one of those is missing from the book, `factcheck check`
   compares the terms with the code, and `tests/test_book.py` runs the commands of the first
   chapters. A model that drifted from the code fails CI, like any other stale doc.

The model is an explanation, not a rename. The word "finding" stays, because it is in
messages, lock files and the skill `sort-portals`. "Base" enters the vocabulary with the
change that introduces one.

## Changes to the merge

### 1. Compare paragraphs, not lines

**Problem.** `same_text()` digests `bare()`, which keeps the line structure. A passage whose
words did not change but whose wrapping did counts as changed: a rewrap re-opens a settled
decision ("the text here changed after the decision"), and a rewrap in helen makes helen's
text look newer during adoption. The wiki lists this as a known limit.

**Change.** Digest and compare paragraphs. `passages()` (`scripts/helen.py:2967`) already
reduces a text to paragraphs, list items, headings and table rows, one per line; build the
comparison digest on it, and use it in `same_text()`, in the digests that `judged()` writes,
and in the portal comparison of `edited_portals()`. The digests of *files* in `files` stay
verbatim: they guard the artifact against hand edits, which are line-level changes.

**Tests.** In `tests/test_portals.py`: a decision survives a rewrap of the local portal; a
rewrap in helen's portal opens no finding; a change of one word still opens one. A rewrapped
copy of helen's text is now reported by `unneeded()` as the same text.

**Docs.** Delete "A rewrapped passage counts as new" from `wiki/internals/known-limits.md` in
the same change, as that page requires. One line in `design-notes.md` records why the
comparison digests are paragraph-based. Adoption still uses `git blame`, which counts a rewrap
as a new day; the base below removes most of that reliance.

### 2. Record an explicit base

**Problem.** When both texts of a rule changed, helen dates each side and keeps the newer. The
text that both sides changed from is implicit. Days are a proxy for that question, and the
proxy fails in a shallow clone ("the day is unknown"), after a rebase, and on the same day.

**Change.** For each rule that a repository replaces, write helen's text as it was at the last
sync to `.helen/portals/base/<name>.md`, next to `local/` and `shared/`. A comparison then
asks "changed since the base", not "which day is newer": helen's text equal to the base means
the local change wins; the local text equal to the base means helen's wins; both different
means a finding, and the finding shows the base beside the days. `git blame` stays as the
method of the first adoption, where no base exists yet. Old lock files have no base, so the
comparison falls back to days until the next sync writes one; that needs no action from a
repository, so the last number of `VERSION` goes up, not the second one.

**Tests.** helen changed only: helen's text wins without a finding. The local side changed
only: it stays without a finding. Both changed: a finding that shows the base. All three in a
repository with no history (a fresh `git init`), which today cannot date anything.

**Docs.** "When your text and helen's differ" in the portals chapter speaks of the base, with
days as the method of adoption. `troubleshooting.md` gains the message of the new fallback.
A dated entry in `design-notes.md` records the decision to keep blame for adoption.

### 3. Carry a pure addition without a finding

**Problem.** One changed word in helen's rule and one appended bullet here open a finding. A
person resolves it by hand, and the usual outcome is a whole local replacement of the rule,
which then stops receiving corrections from helen.

**Change.** With a base, classify the local change: when the local text is the base plus
complete paragraphs at its head or its tail, and helen's text differs from the base, helen
attaches the addition after (or before) its text, writes that to the local portal, and records
the decision as carried. No finding opens. The boundary holds: helen never splices inside its
own text; it attaches a paragraph. An insertion in the middle, a change inside the base text,
or an addition that is not whole paragraphs still opens a finding. When helen's new text
already contains the addition (it arrived through `to-helen`), `unneeded()` reports the local
file, as it does now.

**Tests.** The carried case rewrites the local file and records the decision; a mid-rule
insertion opens a finding; an addition that helen also has is reported as unneeded.

**Docs.** The portals chapter gains the carried decision. `design-notes.md` records the
distinction from the dropped idea "line-level edits of shared text": that idea let a repository
edit the lines of helen's text; this one carries a repository's own paragraph around helen's
text. The distinction is a decision for the maintainer to record with a date.

### 4. Detect a renamed rule

**Problem.** When helen renames a rule, every repository that replaces or drops it fails with
"helen's portal has no rule <old>". The message lists the rules that exist, and nothing
connects old to new.

**Change.** The lock stores the digest of helen's old text for each replaced rule. When a
configured rule is missing, compare that digest with the digests of the rules that exist. On a
match, print the exact repair: write the local file under the new rule name, and change
`[portals.<portal>]`. With no match, compare paragraphs and report the closest rule above a
high share of identical paragraphs as a possibility, and nothing below it.

**Tests.** A rename with unchanged text suggests the new name; a rename with reworded text
reports a possibility; a new unrelated rule reports neither.

**Docs.** An entry in `troubleshooting.md` for the new message.

### 5. Test the merge by generation

**Problem.** Lesson §24: examples that a person thinks of are not enough for a reader of a
format. The merge decides on generated texts of git history, and changes 1–3 change its
decisions. A regression can silently weaken a resolution, which is the portals version of a
guard that got weaker.

**Change.** A generator in the tests builds a base rule and derives helen's version of it
(reword, rewrap, rename, move to another file) and the local version (replace, append, drop,
rewrap, same-day edit), runs the decision logic on each pair, and compares the outcome with a
table of expected decisions. It runs as its own test file, so CI keeps one process per file.
`git merge-file --diff3` on the paragraph-normalized texts confirms the classifier of change 3
in the structured cases; the oracle informs the test, and never decides.

**Docs.** A short section in `wiki/internals/compiling-portals.md`, next to the description of
`compare_guards.py` in its own page.

## Changes to the build

### 6. Steps as portals of a skill

**Problem.** A compiled skill takes the extension whole, and a skill can be compiled only when
it marks one extension step. A repository cannot replace one step of a shared skill. The wiki
lists this as "Only some skills can be compiled".

**Change.** A skill may wrap any step as `block:<name>.step-<n>`, with the machinery that
rules already have. The source skill keeps its markers. The compiled copy emits markers only
around steps that a repository replaces, for the reason that `AGENTS.md` carries no markers on
unchanged rules: an agent reads the file. `[portals.skills]` takes the same `replace`, `drop`
and `after` keys as a portal, with local files named `<name>.step-<n>.md`. A replaced step
keeps its heading and its number, so the citations that `checks/step-refs.py` protects keep
their meaning. `compiled_skill()` generalizes from one marked region to several.

**Tests.** The compiled copy replaces the body of one step and keeps its heading; `check`
reports a stale replacement; `step-refs` passes a replaced step and fails a citation into a
dropped one.

**Docs.** "Compile a skill with its extension" in the portals chapter; "Writing a skill" in
`AGENTS.md` gains the marker convention; `known-limits.md` loses the limit. The order of the
existing pilot holds: `boyscouting` first, the other skills after the pilot in
`nixos-configs` has run, as `_loose-ends/2026-12-28-block-compiler.md` plans.

### 7. Layered extensions

**Problem.** The extension is one file per skill. An organization that shares several
repositories cannot add a layer of its own between the shared skill and the extension of one
repository.

**Change.** The table of a skill in `[portals]` takes `extension = ["org.md", "repo.md"]`, an
ordered list of files in `skills/extensions/`. `compiled_skill()` compiles each with
`moved_text()` and concatenates them in order. The step that reads the extension lists the
files in order. With no setting, the extension stays one file, and nothing changes.

**Tests.** Two layers land in order; the relative links of each are rewritten; a missing layer
is fine.

**Docs.** A setting in the config chapter and the portals chapter; `tests/test_docs.py` fails
without them.

### 8. Check the references into a compiled file

**Problem.** A compile can remove or reword a passage that other files point at: a link of the
form `AGENTS.md#...`, or prose that names a rule. `portals compare` shows the lost passages to
a person, and nothing checks the references.

**Change.** A check in `checks/`, written by `checks sync` with `#: path:`, which reads the
anchors and headings of the compiled file and fails when a tracked file links to an anchor
that the file does not have, or names in backticks a rule that `[portals]` drops. Read-only,
standard library only, like the other checks. The matching forms stay narrow and documented:
markdown links and backticked rule names. Following the rule for new checks, the commit adds
one case that the check has to find and one that it has to leave alone.

**Docs.** An entry in `checks.md`, which `test_docs.py` requires.

## Sources other than helen

**Problem.** `[portals] source` is `helen` or `here`. A set of repositories that share portals
through a repository of their own cannot take `write-plainly` from helen and a portal of their
own from their own source, with sync, check, findings and decisions for both.

**Change.** A portal takes `source` and `ref` in its own table, and the top-level keys stay as
the default. An owner other than helen must be listed in `trusted`, as the other kinds
require. Each portal keeps its own two-way merge, so `adopt`, `choose` and `judged` stay per
rule and per source. The copies for `portals decide` move to
`portals/shared/<source>/<name>.md`, because names can collide across sources. The lock keeps
the old top-level `source` as the default, so old lock files stay valid.

**Tests.** Two sources, one finding each; the refusal for an untrusted owner; `decide` offline
for both sources.

**Docs.** The portals chapter and the config chapter; `trusted` links to its explanation for
the other kinds. This is the largest change, and it lands last.

## What this plan does not propose

- **Line-level edits of shared text.** A splice stops fitting when helen rewords. Change 3
  stays at paragraphs and only attaches, and the design note records the distinction.
- **Rearranging the sections of an existing `AGENTS.md`.** The order of portals is the job of
  `agents` in the config.
- **Markers of helen's own.** The markers are those of the text-portal specification, so that
  `factcheck` reads the same files.
- **Markers on unchanged output.** Agents read `AGENTS.md` in each session; change 6 applies
  the same rule to compiled skills.
- **A merge of more than two parties in one rule.** Sources are separate merges, per portal.
- **A program that decides between two prose texts.** The four choices of `decide` stay, and
  a person answers.

## Pull requests, in order

Each pull request lands on `experimental`, adds its failing test before the fix, runs
`python3 scripts/stamp.py update`, carries its book and wiki changes, and passes
`factcheck check` and the unittests. Each commit passes the tests by itself.

| PR | Change | Depends on | Size |
| --- | --- | --- | --- |
| 1 | The model in the docs: the table above, as a section of the portals chapter, with the terms in `wiki/concepts/` | none | small |
| 2 | Paragraph-normalized comparison | none | small |
| 3 | Rename detection | none | small |
| 4 | The explicit base | none | medium |
| 5 | The generated tests of the merge | 2, 4 | medium |
| 6 | Carrying additions | 4, 5 | medium |
| 7 | The reference check | none | small |
| 8 | Layered extensions | none | small |
| 9 | Steps as portals of a skill | the compiled-skill pilot of issue #84 finished | large |
| 10 | Sources other than helen | 4 | large |

PR 1 is docs-only and can land at any time; it is also the change that makes the rest easier
to review, because each later pull request can say which model event it changes.

## Open questions

1. Does change 3 cross the line of the dropped idea "line-level edits of shared text"? The
   plan holds that it does not, because it attaches paragraphs and never splices. This needs a
   dated decision.
2. Do the file digests of `files` stay verbatim while comparison digests become
   paragraph-based? The plan says yes, and the reason is in change 2.
3. Does a replaced step keep its heading and number, with only the body replaced? The plan
   says yes, for the citations.
4. Where does the model section live: the portals chapter of the book, or a page of its own?
   The plan puts it in the chapter, with the terms in the wiki.
5. Does `trusted` apply to a fork of helen under another owner, once change 10 lands? The
   other kinds require it, and portals should match.

🤖 Generated by an LLM agent
