---
name: sort-portals
description: Sorts the rules of an AGENTS.md into portals that helen shares and portals of the repository, and decides which text to keep when the two differ.
when_to_use: helen.py prints a finding that starts with REVIEW, or a repository starts to compile its AGENTS.md from portals. Also when asked which of two versions of a rule is right, the repository's or helen's.
---

# Sorting portals

**Form:** procedure

## Applies to

`helen.py portals sync` compiles `AGENTS.md` from two kinds of text. A shared portal comes from
helen, and a local portal belongs to one repository. Use this skill in two cases:

| Case | Follow |
| --- | --- |
| `helen.py` printed a finding, which starts with `REVIEW` | [Decide a finding](#decide-a-finding) |
| a repository has an `AGENTS.md` that somebody wrote by hand, and starts to use `[portals]` | [Sort an existing file](#sort-an-existing-file), and then the first case for each finding |

To change a rule in a repository that uses portals already, you do not need this skill. Edit the
file that the portal names as its `source`, and run `portals sync`. For a rule of helen's, write
the new text to `<folder>/portals/local/<portal>.<rule>.md`.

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
  - `<repo>/.helen/skills/extensions/sort-portals.md`
  - `<repo>/.agents/.helen/skills/extensions/sort-portals.md`
- `<helen>` is a checkout of helen, if you have one. Its folder `managed-files/portals/`
  contains the shared portals. Without one, read `<folder>/portals/shared/`, which has the portals that the
  repository uses.

## Decide a finding

1. **Print the findings:**

   ```sh
   python3 <folder>/helen.py portals check --repo <repo>
   ```

   Each one has the name of a portal or a rule, such as `write-plainly.dates`, the file and the
   last change of both texts, and a diff. In the diff, `-` marks the text of the repository and
   `+` marks helen's.

2. **Read both texts, and find out why each one is as it is.** The commit is in the finding. In
   the repository, look for the commit that wrote the words, because the newest one can be a
   move: `git -C <repo> log -S'<words of the rule>' -- AGENTS.md`. For helen's text, use the
   same command in `<helen>` with `-- portals blocks AGENTS.md`, because the folder was
   `blocks/` until 2026-12-29.

3. **Choose one of these:**

   | Choice | When |
   | --- | --- |
   | `take-helen` | helen's text says everything that the text here says, or corrects it |
   | `to-helen` | the text here is better, and is true in a repository that has never seen this one |
   | `local` | the text here is right, and names something that only this repository has, or the user wants a different rule here |
   | `setting` | the texts differ only in a value, such as the name of a branch, and helen's portal has a setting for it |

   A newer date does not make a text right. When each text has something that the other lacks,
   put both parts into one text in the local file, and choose `to-helen` or `local` for it.

4. **Ask the user.** Show both texts, say which choice you recommend, and give the reason in one
   sentence. For several findings, ask about all of them in one message. Do not decide without
   an answer.

5. **Carry out the choice.** For `setting`, first set the value in `[portals.<portal>]` in
   `config.toml`. For `take-helen`, first commit the local file, because the command deletes it
   and refuses when git could not give it back.

   ```sh
   python3 <folder>/helen.py portals decide <name> <choice> --repo <repo>
   ```

   For `to-helen`, open a pull request in helen that puts the text into
   `managed-files/portals/<portal>.md`. Take out names that only this repository has, because helen is public.

6. **Check the result.** `portals check` does not print the finding any more. Read `git -C <repo>
   diff`, which has to contain the choice and nothing else.

## Sort an existing file

1. **List helen's portals and their rules:** `python3 <helen>/scripts/helen.py portals list`.

2. **Read the whole `AGENTS.md`, and sort each passage.** It is one of these:

   - *Shared*: a rule in helen's list says the same, also in other words. A comparison of the
     text does not find these, so compare what the rules say.
   - *Specific to the repository*: everything else, such as commands, paths and decisions.

3. **Put markers around the passages in `AGENTS.md`.** Do not change the text or the order. Give
   a shared rule the name of helen's rule. Put each run of specific passages between two shared
   portals into one portal, with a name of your own:

   ```md
   <!-- block:about -->
   # This repository

   Run `make test` before you commit.
   <!-- /block:about -->

   <!-- block:write-plainly.dates -->
   - Write absolute dates.
   <!-- /block:write-plainly.dates -->
   ```

   A rule that only this repository has, in the middle of a shared portal, gets a portal of its
   own too. Step 4 says where it goes.

4. **List the portals in `config.toml`,** in the order of the file. `after` puts a portal of the
   repository behind a rule of helen's, and `drop` leaves a rule out:

   ```toml
   [portals]
   agents = ["about", "write-plainly"]

   [portals.write-plainly]
   after = { dates = ["time-zones"] }
   drop = ["variables"]
   ```

   Drop a rule only if the repository has the same rule in another section, or if the user does
   not want it.

5. **Commit the markers,** and compare:

   ```sh
   python3 <helen>/scripts/helen.py portals compare --repo <repo>
   ```

   `compare` changes nothing. It lists each passage of the old file that the new one does not
   have. For each of them, say why it can go, or put it into a portal and compare again. A
   heading that is gone breaks the links to it.

   The first lines name each rule that helen's text would replace because its date is later.
   Compare the two texts there too, because the older one can have a part that helen's lacks.
   To keep that part, write the complete rule, with the part in it, to
   `<folder>/portals/local/<portal>.<rule>.md`, and compare again. The file replaces the whole
   rule of helen's, so a file with only the part would drop the rest.

6. **Show the user** the list of passages that go, with your reasons, and the findings. After
   their answer, run `portals sync` with the key that `compare` printed. It writes the text
   between your markers to `<folder>/portals/local/`.

7. **Read the new `AGENTS.md` from start to end,** and run the checks of the repository. Then
   commit, and decide each finding as above.

## If something fails

- **`is in no file`:** a local portal is not in the lists. Add it to `agents` or to `after`.
- **`helen's portal has no rule …`:** the message lists the rules that exist. helen can have
  renamed or removed one. Rename the local file, or give its text a portal of its own.
- **`CLAUDE.md is not the same file as AGENTS.md`:** ask the user before you merge the two files.
- **A finding comes back after a decision:** one of the two texts changed since then. Decide
  again, with the new diff.

_Version: 3_
_Last modified: 2026-12-31_
