# Sharing hooks, rules and templates

helen also writes files that are not skills: GitHub Actions workflows, the templates of
pull requests and issues, and the hooks and rules of Claude Code. This chapter puts a hook,
a rule and a template into a repository that has settings of its own. It shows the one step
that skills do not have: helen **compares** first, and changes a file that was there before
only after you have seen how.

[A walk-through](walkthrough.md) explains how to read the blocks. This chapter starts again
in an empty directory.

## Start with a repository that has settings

<!-- walkthrough: run -->
```console
$ git clone -q https://github.com/NireBryce/helen
$ git init -q demo
$ cd demo
```

A **hook** is a script that Claude Code runs at some moment. `.claude/settings.json` says
which script runs when. Save this as `.claude/settings.json`, as settings that the
repository had already:

<!-- walkthrough: file .claude/settings.json -->
```json
{
  "permissions": {
    "allow": ["Bash(make test)"]
  }
}
```

Each kind of file has a table in `.helen/config.toml`. This one asks for the hook
`git-guard`, which stops git commands that would lose work, for the rule about scripts, and
for the template of pull requests. Save it as `.helen/config.toml`:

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

That `sync` wrote no hook, rule or template: it is for skills and for `helen.py` itself.
Each other kind has commands of its own, `helen.py hooks sync` and so on.

## Write what is new

The repository has no rule and no template yet, so nothing of its own would change:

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

helen says what is `left to do` when a file needs something that helen does not change
itself, such as a setting on GitHub.

## Change what is there

The hook is different, because it needs an entry in the settings that you have. `sync`
refuses:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py hooks sync
this changes what this repository has: .claude/settings.json
Run hooks compare with the same options, read it, and pass the key that it prints with --seen
```

`compare` changes nothing. It says what would change, and prints a key:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py hooks compare
.claude/settings.json would run git-guard-pretooluse.sh on PreToolUse (Bash)

Read the old file too: this reads its text and does not know all of it.
A setting can keep what it has (`hooks list` has them). To go on, run hooks sync
with the same options and --seen c9c52dc903
```

The key stands for exactly this change to exactly this file. When either one changes before
you sync, the key no longer fits, and `sync` refuses again.

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py hooks sync --seen c9c52dc903
wrote .agents/hooks/git-guard-pretooluse.sh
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

The permission is still there. helen writes the whole file again, so a list on one line gets
a line for each item.

## Check all of them at once

`helen.py check` covers every table in `config.toml`:

<!-- walkthrough: run -->
```console
$ python3 .helen/helen.py check
ok: 0 shared, 0 local
$ git add -A
$ git commit -qm "feat: a guard, a rule and a template from helen"
```

The line counts skills only. The check of the hook also reads the settings, because a hook
that nothing runs looks the same as one that has nothing to say. Take the entry out, and it
is reported:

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

What a repository needs to say for itself goes into a setting, and not into the file that
helen wrote. The template has a setting for a note under "Verified". `helen.py templates
list`, in a helen checkout, prints them all. Save this as `.helen/config.toml`:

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

No key was needed, because the file is one that helen wrote. This is also true of `sync
--update`: read `git diff` after it, because `compare` does not show what changes in helen's
own files.

## Stop using one

Take the name off the list and sync. helen removes the files, and the entry in the settings:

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
removed .agents/hooks/heredoc_data.py, which is not listed any more
removed .agents/hooks/shell_vars.py, which is not listed any more
wrote .claude/settings.json
synced 0 hook(s) from helen 28fad7beba54
```

Keep the table, with an empty list, until you have synced. `check` reports a table that is
gone while its files are still there.

## Next

- [Workflows](workflows.md), [Templates](templates.md) and [Hooks and
  rules](hooks-and-rules.md) list what helen has and the settings of each.
- [How it works](how-it-works.md) explains the source, the lock and the key.
