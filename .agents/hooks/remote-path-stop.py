#!/usr/bin/env python3
# Written by `helen.py hooks sync` from this repository's managed-files/hooks/. Edit the
# file there, and run that command: `helen.py check` fails on an edit here.
"""Stop hook. `git remote set-url` changes the repository of the folder that it runs in. A
user who copies one from a reply into the wrong terminal changes another repository, and git
prints nothing (§30 in helen's lessons).

When the agent's text in this turn has a `git remote set-url` with a URL, and without a full
path after `-C` or `--git-dir`, the hook stops the agent once and asks for the command with
the path. The reply is on the screen by then, so the agent can only add the correct command.

`stop_hook_active` says that some hook has stopped this turn already. The hook then reads what
came after that, but only when the transcript shows the message of another hook and none of its
own. In any other case it does nothing, so it cannot loop.

Claude Code gives the last reply to the hook as `last_assistant_message`, also when it is not in
the transcript yet (seen in 2.1.332, on 2026-12-29).

The hook `git-guard` checks the commands that the agent runs itself. This hook reads only the
text of replies. It is a reminder and not a gate: when it cannot read its input, it does nothing.
"""
import json
import os
import re
import sys

# One word of a shell command. A part in quotes can have spaces, as in '/a b'.
WORD = r"""(?:'[^']*'|"[^"]*"|[^\s`|;&'"])+"""
# COMMAND matches the options before `remote`, the name of the remote, and then a variable or
# a word with the signs of a URL. A text without those only mentions the command.
COMMAND = re.compile(
    r"\bgit(?P<options>(?:[ \t]+-" + WORD
    + r"(?:[ \t]+(?!-|remote[ \t]+set-url\b)" + WORD + r")?)*)"
    r"[ \t]+remote[ \t]+set-url(?:[ \t]+--?[a-z]+)*[ \t]+['\"]?\w[\w./-]*['\"]?[ \t]+"
    r"(?=" + WORD + r")['\"]?(?:(?P<variable>\$)|[^\s`'\"]*[:/])")
# A `<` starts a placeholder, as in `-C <repo>`. HOME is the only variable that counts here,
# because another one can be empty, and git then acts on the folder of the terminal.
FULL_PATH = re.compile(
    r"""(?:^|\s)(?:-C[ \t]+|--git-dir[= \t]+)['"]?"""
    r"(?:/|~(?=/|\s|$)|(?:\$HOME|\$\{HOME\})(?=['\"]?(?:/|\s|$))"
    r"|<)")
# The shell stops at `${repo:?}` when the variable is empty. It counts only in a line of a
# script, where the URL is a variable too. With a URL that is written out, it does not count,
# because a terminal can still have the variable from earlier work.
CHECKED_VARIABLE = re.compile(
    r"""(?:^|\s)(?:-C[ \t]+|--git-dir[= \t]+)['"]?\$\{(?!(?:OLD)?PWD\b)\w+:\?""")
# Claude Code writes the message of a hook that stops a turn as an entry of the user.
FEEDBACK = "Stop hook feedback:"
REMINDER = (
    "Your reply has a 'git remote set-url' that does not say which repository it changes. If "
    "the user pastes it into the wrong terminal, it changes another repository. Give the "
    "command again with the full path, and say that it replaces the first one: git -C "
    "/full/path remote set-url <name> <url>. In a script, use ${repo:?}, which cannot be "
    "empty, and set it to a full path. If the text only quotes a command that somebody ran "
    "before, finish again unchanged.")


def load_entries(path):
    entries = []
    with open(path, encoding="utf-8") as transcript:
        for line in transcript:
            try:
                entries.append(json.loads(line))
            except ValueError:
                continue
    return [entry for entry in entries if isinstance(entry, dict)]


def blocks_of(entry):
    message = entry.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [block for block in content or [] if isinstance(block, dict)]


def last_turn(entries):
    """What came after the last message of the user. In the transcript, the results of tools
    are also entries of type user, and they have no text. The entry with the text of a skill
    that the agent loads does have text, and its `sourceToolUseID` shows that a tool put it
    there."""
    start = 0
    for index, entry in enumerate(entries):
        if entry.get("type") == "user" and not entry.get("sourceToolUseID") \
                and any(block.get("type") == "text" for block in blocks_of(entry)):
            start = index + 1
    return [block for entry in entries[start:] if entry.get("type") == "assistant"
            for block in blocks_of(entry)]


def lacks_path(text):
    # A backslash at the end of a line joins it to the next one.
    return any(not FULL_PATH.search(match["options"])
               and not (match["variable"] and CHECKED_VARIABLE.search(match["options"]))
               for match in COMMAND.finditer(text.replace("\\\n", " ")))


def stopped_by_others(entries):
    """Whether other hooks have stopped this turn, and this one has not. After this hook asks,
    its own message is an entry of the user, and the function does not take that entry for the
    start of a new turn."""
    messages = []
    for entry in entries:
        texts = [str(block.get("text", "")) for block in blocks_of(entry)
                 if block.get("type") == "text"]
        if entry.get("type") != "user" or entry.get("sourceToolUseID") or not texts:
            continue
        if entry.get("isMeta") and texts[0].startswith(FEEDBACK):
            messages.append("\n".join(texts))
        else:
            messages = []           # a new turn, as in `last_turn`
    return bool(messages) and not any(REMINDER in message for message in messages)


def main():
    try:
        payload = json.load(sys.stdin)
        path, last = payload.get("transcript_path"), payload.get("last_assistant_message")
        entries = load_entries(path) if path and os.path.isfile(path) else []
        if payload.get("stop_hook_active") and not stopped_by_others(entries):
            return 0
        texts = [str(block.get("text", "")) for block in last_turn(entries)
                 if block.get("type") == "text"]
        if not any(map(lacks_path, [*texts, last if isinstance(last, str) else ""])):
            return 0
    except Exception:  # A reminder must never keep the agent from stopping.
        return 0
    print(json.dumps({"decision": "block", "reason": REMINDER}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
