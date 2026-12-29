#!/usr/bin/env python3
#: about: asks for the path of the repository in a git remote command that a reply shows
#: path: .agents/hooks/remote-path-stop.py
#: on: Stop 30
"""Stop hook. `git remote set-url` changes the repository of the folder that it runs in. A
user who copies one from a reply into the wrong terminal changes another repository, and git
prints nothing (§30 in helen's lessons).

When the agent's text in this turn has a `git remote set-url` with a URL, and without a full
path after `-C` or `--git-dir`, the hook stops the agent once and asks for the command with
the path. The reply is on the screen by then, so the agent can only add the correct command.
The second time `stop_hook_active` is set, and the hook does nothing, so it cannot loop.

The hook `git-guard` checks the commands that the agent runs itself. This one reads only
text. It is a reminder and not a gate: when it cannot read the transcript, it does nothing.
"""
import json
import re
import sys

# One word of a shell command. A part in quotes can have spaces, as in '/a b'.
WORD = r"""(?:'[^']*'|"[^"]*"|[^\s`|;&'"])+"""
# The options before `remote`, the name of the remote, and something with the signs of a
# URL. Without one, the text only mentions the command.
COMMAND = re.compile(
    r"\bgit(?P<options>(?:[ \t]+-" + WORD + r"(?:[ \t]+(?!-|remote\b)" + WORD + r")?)*)"
    r"[ \t]+remote[ \t]+set-url(?:[ \t]+--?[a-z]+)*[ \t]+[\w.-]+[ \t]+"
    r"(?=" + WORD + r")['\"]?[^\s`'\"]*[:/]")
# `<` is for a placeholder, as in `-C <repo>`.
FULL_PATH = re.compile(r"""(?:^|\s)(?:-C[ \t]+|--git-dir[= \t]+)['"]?(?:/|~/|\$HOME/|<)""")
REMINDER = (
    "Your reply has a 'git remote set-url' that does not say which repository it changes. If "
    "the user pastes it into the wrong terminal, it changes another repository. Give the "
    "command again with the full path, and say that it replaces the first one: git -C "
    "/full/path remote set-url <name> <url>. If the text only quotes a command that somebody "
    "ran before, finish again unchanged.")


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
    """What came after the last message of the user. The results of tools are entries of
    the user too, and have no text. The text of a skill that the agent loads is one with
    text, and `sourceToolUseID` says that a tool put it there."""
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
               for match in COMMAND.finditer(text.replace("\\\n", " ")))


def main():
    try:
        payload = json.load(sys.stdin)
        if payload.get("stop_hook_active") or not payload.get("transcript_path"):
            return 0
        turn = last_turn(load_entries(payload["transcript_path"]))
        if not any(block.get("type") == "text" and lacks_path(str(block.get("text", "")))
                   for block in turn):
            return 0
    except Exception:  # A reminder must never keep the agent from stopping.
        return 0
    print(json.dumps({"decision": "block", "reason": REMINDER}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
