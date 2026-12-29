---
name: sort-blocks
description: Sorts the rules of an AGENTS.md into blocks that helen shares and blocks of the repository, and decides which text to keep when the two differ.
when_to_use: helen.py prints a finding that starts with REVIEW, or a repository starts to compile its AGENTS.md from blocks. Also when asked which of two versions of a rule is right, the repository's or helen's.
---

# Sorting blocks

**Form:** procedure

## Applies to

`helen.py blocks sync` compiles `AGENTS.md` from two kinds of text. A shared block comes from
helen, and a local block belongs to one repository. Use this skill in two cases:

| Case | Follow |
| --- | --- |
| `helen.py` printed a finding, which starts with `REVIEW` | [Decide a finding](#decide-a-finding) |
| a repository has an `AGENTS.md` that somebody wrote by hand, and starts to use `[blocks]` | [Sort an existing file](#sort-an-existing-file), and then the first case for each finding |

To change a rule in a repository that uses blocks already, you do not need this skill. Edit the
file that the block names as its `source`, and run `blocks sync`. For a rule of helen's, write
the new text to `<folder>/blocks/local/<block>.<rule>.md`.

## Why this exists

When a rule differs between a repository and helen, a program cannot tell whether the
difference is intended, or which text is right. helen compares the dates and keeps the text of
the repository when they do not settle it. An agent can read both texts and their history and
recommend a choice. The user makes it, because one choice deletes text of the repository, and
another one needs a change to helen.

## Before you start

- `<repo>` is the repository that contains the `AGENTS.md`. `<folder>` is its config folder,
  `<repo>/.helen` or `<repo>/.agents/.helen`. Do all work in a worktree of `<repo>` (skill
  `use-a-worktree`).
- Read whichever of these files exists, and follow it where it differs from this one:
  - `<repo>/.helen/skills/extensions/sort-blocks.md`
  - `<repo>/.agents/.helen/skills/extensions/sort-blocks.md`
- `<helen>` is a checkout of helen, if you have one. Its folder `blocks/` contains the shared
  blocks. Without one, read `<folder>/blocks/shared/`, which has the blocks that the
  repository uses.

## Decide a finding

1. **Print the findings:**

   ```sh
   python3 <folder>/helen.py blocks check --repo <repo>
   ```

   Each one has the name of a block or a rule, such as `write-plainly.dates`, the file and the
   last change of both texts, and a diff. In the diff, `-` marks the text of the repository and
   `+` marks helen's.

2. **Read both texts, and find out why each one is as it is.** The commit is in the finding. In
   the repository, look for the commit that wrote the words, because the newest one can be a
   move: `git -C <repo> log -S'<words of the rule>' -- AGENTS.md`. For helen's text, use the
   same command in `<helen>` with `-- blocks AGENTS.md`.

3. **Choose one of these:**

   | Choice | When |
   | --- | --- |
   | `take-helen` | helen's text says everything that the text here says, or corrects it |
   | `to-helen` | the text here is better, and is true in a repository that has never seen this one |
   | `local` | the text here is right, and names something that only this repository has, or the user wants a different rule here |
   | `setting` | the texts differ only in a value, such as the name of a branch, and helen's block has a setting for it |

   A newer date does not make a text right. When each text has something that the other lacks,
   put both parts into one text in the local file, and choose `to-helen` or `local` for it.

4. **Ask the user.** Show both texts, say which choice you recommend, and give the reason in one
   sentence. For several findings, ask about all of them in one message. Do not decide without
   an answer.

5. **Carry out the choice.** For `setting`, first set the value in `[blocks.<block>]` in
   `config.toml`. For `take-helen`, first commit the local file, because the command deletes it
   and refuses when git could not give it back.

   ```sh
   python3 <folder>/helen.py blocks decide <name> <choice> --repo <repo>
   ```

   For `to-helen`, open a pull request in helen that puts the text into `blocks/<block>.md`.
   Take out names that only this repository has, because helen is public.

6. **Check the result.** `blocks check` does not print the finding any more. Read `git -C <repo>
   diff`, which has to contain the choice and nothing else.

## Sort an existing file

1. **List helen's blocks and their rules:** `python3 <helen>/scripts/helen.py blocks list`.

2. **Read the whole `AGENTS.md`, and sort each passage.** It is one of these:

   - *Shared*: a rule in helen's list says the same, also in other words. A comparison of the
     text does not find these, so compare what the rules say.
   - *Specific to the repository*: everything else, such as commands, paths and decisions.

3. **Put markers around the passages in `AGENTS.md`.** Do not change the text or the order. Give
   a shared rule the name of helen's rule. Put each run of specific passages between two shared
   blocks into one block, with a name of your own:

   ```md
   <!-- block:about -->
   # This repository

   Run `make test` before you commit.
   <!-- /block:about -->

   <!-- block:write-plainly.dates -->
   - Write absolute dates.
   <!-- /block:write-plainly.dates -->
   ```

   A rule that only this repository has, in the middle of a shared block, gets a block of its
   own too. Step 4 says where it goes.

4. **List the blocks in `config.toml`,** in the order of the file. `after` puts a block of the
   repository behind a rule of helen's, and `drop` leaves a rule out:

   ```toml
   [blocks]
   agents = ["about", "write-plainly"]

   [blocks.write-plainly]
   after = { dates = ["time-zones"] }
   drop = ["variables"]
   ```

   Drop a rule only if the repository has the same rule in another section, or if the user does
   not want it.

5. **Commit the markers,** and compare:

   ```sh
   python3 <helen>/scripts/helen.py blocks compare --repo <repo>
   ```

   `compare` changes nothing. It lists each passage of the old file that the new one does not
   have. For each of them, say why it can go, or put it into a block and compare again. A
   heading that is gone breaks the links to it.

   The first lines name each rule that helen's text would replace because its date is later.
   Compare the two texts there too, because the older one can have a part that helen's lacks.
   To keep that part, write the complete rule, with the part in it, to
   `<folder>/blocks/local/<block>.<rule>.md`, and compare again. The file replaces the whole
   rule of helen's, so a file with only the part would drop the rest.

6. **Show the user** the list of passages that go, with your reasons, and the findings. After
   their answer, run `blocks sync` with the key that `compare` printed. It writes the text
   between your markers to `<folder>/blocks/local/`.

7. **Read the new `AGENTS.md` from start to end,** and run the checks of the repository. Then
   commit, and decide each finding as above.

## If something fails

- **`is in no file`:** a local block is not in the lists. Add it to `agents` or to `after`.
- **`helen's block has no rule …`:** the message lists the rules that exist. helen can have
  renamed or removed one. Rename the local file, or give its text a block of its own.
- **`CLAUDE.md is not the same file as AGENTS.md`:** ask the user before you merge the two files.
- **A finding comes back after a decision:** one of the two texts changed since then. Decide
  again, with the new diff.

_Version: 2_
_Last modified: 2026-12-29_
