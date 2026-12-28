---
name: new-flake-input
description: Adds or bumps an external flake input, locks only that input, and proves that a check it provides really runs.
when_to_use: Adding an entry to a flake's inputs, using another flake's package or check, or updating one input to a newer revision.
---

# Adding or bumping a flake input

**Form:** procedure

## Applies to

Use this skill to add an `inputs.<name>` to a `flake.nix`, or to move one
existing input to a newer revision. A package that nixpkgs already has needs no
new input. Updating every input at once is a different task: `nix flake update`
with no name moves them all.

## Why this exists

Two mistakes are easy to make here, and the usual commands do not report them.
Locking can move inputs nobody meant to touch, or bring in a second nixpkgs,
and the flake still evaluates. `nix flake check --no-build` prints
`all checks passed!` for a check that fails when built, because it evaluates
the check and never runs it.

## Before you start

- Do all the work in a worktree (skill `use-a-worktree`).
- The target repository is the one you will change. It can differ from the one
  the session started in. `<repo>` below is its path, and `<flake>` is the
  directory in it that holds `flake.nix`.
- `<skill>` is the directory that holds this file.

| Task | Steps |
| --- | --- |
| Add an input | 1, then 2 to 9 |
| Bump an input | 1, then "Bumping an input" |

## Steps

1. **Read the target repository's own conventions.** Find its top directory
   with `git -C <repo> rev-parse --show-toplevel`, then read whichever of these
   exists:

   - `<top>/.helen/skills/extensions/new-flake-input.md`
   - `<top>/.agents/.helen/skills/extensions/new-flake-input.md`

   Follow the extension where it differs from this file. If neither exists,
   read the repository's `AGENTS.md` or `CLAUDE.md` for the command CI runs,
   and say in your report that the repository has no extension.

2. **Read the source's `flake.nix`.** Note what it exports and which inputs it
   takes. CI has to be able to fetch it, so it is public or the workflow has a
   token for it. An input's code runs on every machine that builds it: tell the
   user when nobody has reviewed the source.

3. **Add the input**, with a comment that says what it is for. For each input
   it shares with this flake, add a `follows` line so that only one copy is
   fetched and evaluated:

   ```nix
   # <what it is for>
   tool = {
     url = "github:<owner>/<repo>";
     inputs.nixpkgs.follows = "nixpkgs";
   };
   ```

   Leave `follows` out when the input's own documentation says it must keep its
   pinned nixpkgs, for example so that its binary cache matches. A `github:`
   URL can name a tag, `github:<owner>/<repo>/<tag>`, and then the input moves
   only when someone changes the tag.

4. **Run `git add` on every new file.** A flake in a git repository sees only
   files git knows.

5. **Lock only that input**, then check the result:

   ```sh
   nix flake update <name> --flake <repo>/<flake>
   python3 <skill>/scripts/lock_changes.py --repo <repo> --flake <flake> <name>
   ```

   `lock_changes.py` compares `flake.lock` with the committed one and ends with
   `ok: only <name> changed`. It fails when another input moved, when `<name>`
   did not change, and when `<name>` brings a second copy of an input the flake
   already has. It finds a copy by its name, so also look in the lines that it prints
   for a copy under another name, such as `<name>/pkgs`. For an input that must keep
   its own copy, pass `--allow-copy nixpkgs`. Leave `--flake` out when the
   repository's `.helen/config.toml` sets it or the flake is at the top.

6. **Use it.** In a flake with a `system`, the package is
   `inputs.<name>.packages.${system}.default`. With flake-parts, it is
   `inputs'.<name>.packages.default` inside `perSystem`. In a flake that is in
   a subdirectory, `self.outPath` is that subdirectory, and
   `self.sourceInfo.outPath` is the top of the repository.

7. **Make a check run, not only evaluate.** If the input provides a check,
   find the command CI runs. When it is `nix flake check --no-build`, add a
   command that builds the check, and add that command to what CI runs:

   ```sh
   nix build --no-link '<repo>/<flake>#checks.<system>.<check>'
   ```

   Without `--no-build`, `nix flake check` builds the checks for the current
   system only.

8. **Show that the check can fail.** Break the thing it guards, run the command
   from step 7, and read a non-zero exit status and the finding in the log. Then
   restore it and see the command pass. Read the exit status of `nix` itself:
   after `nix ... | tail`, `$?` is the status of `tail`.

9. **Report** in the commit or PR: what the input is for, whether it is used
   only at build time or ends up in what the flake installs, and whether anyone
   has reviewed the source. Update any doc that lists the inputs or the checks.
   Name what you saw: *evaluates*, *builds*, or *failed when it should*.

## Bumping an input

Make a bump its own change unless a feature needs it. A failure then has one
possible cause.

1. Move the one input and check the lock file as in step 5. When the URL names a
   tag, change the tag first.
2. Read the upstream commits between the two revisions `lock_changes.py`
   printed: `git log <old>..<new>` in a clone. Note each one that changes
   something this repository reads, such as an option's name, a message, a
   path's form, an exit status or a flag.
3. Find what uses it here: search the repository for `<name>` and for each
   command it provides, including scripts, hooks and CI. Read how each one uses
   the changed output, and confirm that the new form still works.
4. Run the command from step 7, and the input's own tests if the repository
   runs them.
5. Report what the upstream commits change for this repository, with each use
   from item 3 and what you checked about it. Say so if you did not read them.

## If something fails

- **`lock_changes.py` says another input moved.** Restore the committed lock file
  with `git -C <repo> stash push -- <flake>/flake.lock`, then lock again with the
  input's name. `nix flake update` with no name moves every input.
- **It reports a second copy of an input that has a `follows` line.** The name
  in the line is probably misspelled. Nix prints `input '<name>' has an
  override for a non-existent input` as a warning and goes on.
- **A new file does not exist to Nix.** It is untracked. Go back to step 4.
- **The check passes after step 8 broke what it guards.** It did not run, or
  it read a copy without your edit. Check that the command builds the check, and
  that the edit is in a file git tracks.
- **`nix flake lock --update-input` prints a deprecation warning.** Use
  `nix flake update <name>`.

_Version: 1_
_Last modified: 2026-12-27_
