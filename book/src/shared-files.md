# Sharing hooks, rules and templates

<!-- block:llm-notice -- from .agents/blocks/llm-notice.md; edit it there -->

> _An LLM (Claude, through Claude Code) wrote this page. The maintainer checks it, but mistakes can slip through._

---

<!-- /block:llm-notice -->

helen also has files that are not skills: GitHub Actions workflows, templates for pull
requests and issues, hooks and rules for Claude Code, and scripts that check a
repository. This chapter adds a hook, a rule and a template to a repository that already
has settings for Claude Code. When one of these files would change something that you
already have, helen shows you the change and waits for your confirmation.

Read [A walk-through](walkthrough.md) first. This chapter shows commands, output and files
in the same way. Run its commands in a new, empty directory.

## Create the example repository

Clone helen, and create an empty repository next to it:

<!-- walkthrough: run -->
```console
$ git clone -q https://github.com/NireBryce/helen
$ git init -q demo
$ cd demo
```

Save this as `.claude/settings.json`. It stands for the settings of Claude Code that a
repository has before it uses helen:

<!-- walkthrough: file .claude/settings.json -->
```json
{
  "permissions": {
    "allow": ["Bash(make test)"]
  }
}
```

`.helen/config.toml` has one table for hooks, one for rules and one for templates. The
file below asks for one of each:

- `git-guard` is a **hook**, a script that Claude Code runs at a certain moment. This
  one runs before each shell command, and stops git commands that would lose work.
- `scripts` is a **rule**, a page that Claude Code reads when it opens a matching file.
  This one is about writing scripts.
- `pull-request` is the template for the description of a pull request.

Save this as `.helen/config.toml`:

<!-- walkthrough: file .helen/config.toml -->
```toml
skills = []

[hooks]
scripts = ["git-guard"]

[rules]
topics = ["scripts"]

[templates]
files = ["pull-request"]
```

<!-- walkthrough: run -->
```console
$ git add -A
$ git commit -qm "docs: the config of helen"
$ python3 ../helen/scripts/helen.py sync
linked .claude/skills
synced 0 skill(s) from helen 28fad7beba54
```

`helen.py sync` copies only skills and `helen.py` itself. Hooks, rules and templates
have separate commands: `helen.py hooks sync`, `helen.py rules sync` and
`helen.py templates sync`. This chapter runs them one at a time. `helen.py sync --all`
runs `sync` for the skills and for every table at once.

## Add the rule and the template

`compare` says which of your files a `sync` would change. The repository has no rule and
no template, so a `sync` would change none:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py rules compare
nothing that this repository has changes
$ python3 .helen/helen.py rules sync
wrote .claude/rules/helen/scripts.md
synced 1 rule(s) from helen 28fad7beba54
$ python3 .helen/helen.py templates sync
wrote .github/PULL_REQUEST_TEMPLATE.md
synced 1 template(s) from helen 28fad7beba54
left to do: the default branch to have it, because GitHub reads templates only from there
```

A line that starts with `left to do` names a step that you have to do yourself. Here you
have to merge the template into the default branch.

## Add the hook

Claude Code runs a hook only if `.claude/settings.json` has an entry for it. Adding the
entry changes a file that you already have, so `sync` refuses:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py hooks sync
this changes what this repository has: .claude/settings.json
Run hooks compare with the same options, read it, and pass the key that it prints with --seen
```

Run `compare`. It changes no files. It prints the change and a key:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py hooks compare
.claude/settings.json would run git-guard-pretooluse.sh on PreToolUse (Bash)

Read the old file too: this reads its text and does not know all of it.
A setting can keep what it has (`hooks list` has them). To go on, run hooks sync
with the same options and --seen c9c52dc903
```

Pass the key to `sync` to confirm the change. The key is valid only for the change that
you saw: if the settings file or the hook changes first, `sync` refuses again.

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py hooks sync --seen c9c52dc903
wrote .agents/hooks/git-guard-pretooluse.sh
wrote .agents/hooks/git_guard.py
wrote .agents/hooks/heredoc_data.py
wrote .agents/hooks/shell_vars.py
wrote .claude/settings.json
synced 1 hook(s) from helen 28fad7beba54
$ git diff .claude/settings.json | grep '^[-+] '
-    "allow": ["Bash(make test)"]
+    "allow": [
+      "Bash(make test)"
+    ]
+  },
+  "hooks": {
+    "PreToolUse": [
+      {
+        "matcher": "Bash",
+        "hooks": [
+          {
+            "type": "command",
+            "command": "\"$CLAUDE_PROJECT_DIR/.agents/hooks/git-guard-pretooluse.sh\"",
+            "timeout": 30
+          }
+        ]
+      }
+    ]
```

The diff shows the new entry under `hooks`. The permission `Bash(make test)` has not
changed, but helen reformats the file, so the list now has one item on each line.

## Check the files

`helen.py check` checks the hooks, rules and templates together with the skills:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py check
ok: 0 shared, 0 local
$ git add -A
$ git commit -qm "feat: a guard, a rule and a template from helen"
```

The `ok` line counts only skills, so it says 0 here.

`check` also reports a hook that has no entry in the settings, because Claude Code gives
no error for it. To see this, save the old settings again as `.claude/settings.json`:

<!-- walkthrough: file .claude/settings.json -->
```json
{
  "permissions": {
    "allow": ["Bash(make test)"]
  }
}
```

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py check
git-guard-pretooluse.sh does not run on PreToolUse (Bash), by .claude/settings.json; run hooks sync
$ git checkout -q -- .claude/settings.json
$ python3 .helen/helen.py check
ok: 0 shared, 0 local
```

## Change a setting

To adapt a file that helen wrote, change its settings in `config.toml`. An edit to the
file itself makes `check` fail. [Templates](templates.md) lists the settings of the
template for pull requests. This example uses `verified`, which adds a note to one of
the template's sections. Save this as `.helen/config.toml`:

<!-- walkthrough: file .helen/config.toml -->
```toml
skills = []

[hooks]
scripts = ["git-guard"]

[rules]
topics = ["scripts"]

[templates]
files = ["pull-request"]

[templates.pull-request]
verified = "CI runs `make test`. Say here what it cannot see."
```

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py check
[templates] changed since the last sync; run templates sync
$ python3 .helen/helen.py templates sync
wrote .github/PULL_REQUEST_TEMPLATE.md
synced 1 template(s) from helen 28fad7beba54
left to do: the default branch to have it, because GitHub reads templates only from there
$ git diff .github | grep '^[-+][^-+]'
+<!-- CI runs `make test`. Say here what it cannot see. -->
```

This `sync` needed no key, because helen wrote the file that it changed. `compare` also
prints changes to files that helen wrote. To see what a newer version of helen would change,
run `compare --update` before `sync --update`.

## Remove the hook

Remove `git-guard` from the list in `config.toml`, and run `sync`. helen deletes the
files of the hook and its entry in the settings:

<!-- walkthrough: file .helen/config.toml -->
```toml
skills = []

[hooks]
scripts = []

[rules]
topics = ["scripts"]

[templates]
files = ["pull-request"]

[templates.pull-request]
verified = "CI runs `make test`. Say here what it cannot see."
```

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py hooks sync
removed .agents/hooks/git-guard-pretooluse.sh, which is not listed any more
removed .agents/hooks/git_guard.py, which is not listed any more
removed .agents/hooks/heredoc_data.py, which is not listed any more
removed .agents/hooks/shell_vars.py, which is not listed any more
wrote .claude/settings.json
synced 0 hook(s) from helen 28fad7beba54
```

If the hook has a table with settings, such as `[hooks.git-guard]`, delete that table
before you run `sync`. Delete the `[hooks]` table only after this `sync`. If you delete
`[hooks]` first, the files of the hook stay, and `check` reports them.

## Next

- [Workflows](workflows.md), [Templates](templates.md), [Hooks and
  rules](hooks-and-rules.md) and [Checks](checks.md) list helen's files and their
  settings.
- [How it works](how-it-works.md) explains the lock file and the key.
