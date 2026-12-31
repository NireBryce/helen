#!/usr/bin/env python3
#: about: asks once for the list of choices that the user did not ask for
#: path: .agents/hooks/choices-reminder-stop.py
#: on: Stop 30
#: text changing-commands = []
"""Stop hook. A report on a change should end with the choices that the agent made and the
user did not ask for, because the user cannot object to a choice that they never saw. A
report without the list looks the same whether there were no choices or the agent forgot.

When a turn edited a file or ran a command that changes something, and no text in it
contains "Choices I made", the hook stops the agent once and asks for the list. The agent
adds it, or ends the turn again as it is. The second time, `stop_hook_active` is set in the
input, and the hook does nothing, so it cannot loop.

A turn is everything after the last message of the user. `git commit`, `push`, `merge`,
`rebase` and `cherry-pick`, the `gh` commands that write to an issue or a pull request,
a request of `gh api` that is not a GET, `ship.py open` and `land`, `sed -i`, and a `tee`
into a file count as a change, and so do the `changing-commands` of the repository.

It is a reminder and not a gate: when it cannot read the transcript, it does nothing.
"""
import json
import re
import sys

CHANGING_COMMANDS = @changing-commands@
PHRASE = "choices i made"
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
# One word of a shell command. A part in quotes can have spaces, as in '/a b'.
WORD = r"""(?:'[^']*'|"[^"]*"|[^\s|;&'"])+"""
# `name=value` can come between the words, as in `just host=laptop switch`.
CHANGES = re.compile("|".join([
    r"(?:^|[^\w-])(?:git\s+(?:-[cC]\s+" + WORD + r"\s+|--" + WORD + r"\s+)*"
    r"(?:commit|push|merge|rebase|cherry-pick)\b"
    r"|gh\s+(?:pr|issue)\s+(?:create|merge|close|comment|edit)\b"
    # A field makes a request of `gh api` a POST, unless it says that it is a GET.
    r"|gh\s+api\b(?![^|;&\n]*\s(?:-X|--method)[\s=]*GET\b)"
    r"(?=[^|;&\n]*\s(?:-X|--method\b|-[fF]\b|--(?:raw-)?field\b|--input\b))"
    r"|ship\.py\s+(?:open|land)\b"
    # The `-i` of sed can come after other options, and a suffix can follow it, as in `-i.bak`.
    r"|sed(?:[ \t]+" + WORD + r")*?[ \t]+(?:-[nErsuz]*i|--in-place\b)"
    # `tee` writes no file when one of these is its only target.
    r"|tee(?!\s+(?:-\S+\s+)*/dev/(?:stderr|stdout|tty|null)\s*(?:$|[|;&)\n]))\s)",
    *(r"(?:^|[^\w-])" + r"\s+(?:\w+=\S+\s+)*".join(map(re.escape, command.split()))
      + r"(?![\w-])" for command in CHANGING_COMMANDS if command.split())]))
REMINDER = (
    "This turn changed something, and the report has no section 'Choices I made that you "
    "didn't ask for'. If you chose a default, added or dropped scope, or did something "
    "differently from the obvious way, end the report with that list, one line each with "
    "how to reverse it. If there were no such choices, finish again unchanged and leave "
    "the section out.")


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


def changes_something(block):
    if block.get("type") != "tool_use":
        return False
    command = (block.get("input") or {}).get("command")
    return block.get("name") in EDIT_TOOLS or (
        block.get("name") == "Bash" and isinstance(command, str)
        # A backslash at the end of a line joins it to the next one.
        and bool(CHANGES.search(command.replace("\\\n", " "))))


def main():
    try:
        payload = json.load(sys.stdin)
        if payload.get("stop_hook_active") or not payload.get("transcript_path"):
            return 0
        turn = last_turn(load_entries(payload["transcript_path"]))
        listed = any(block.get("type") == "text"
                     and PHRASE in str(block.get("text", "")).lower() for block in turn)
        if listed or not any(map(changes_something, turn)):
            return 0
    except Exception:  # A reminder must never keep the agent from stopping.
        return 0
    print(json.dumps({"decision": "block", "reason": REMINDER}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
