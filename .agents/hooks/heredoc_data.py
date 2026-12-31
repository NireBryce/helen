#!/usr/bin/env python3
# Written by `helen.py hooks sync` from this repository's managed-files/hooks/. Edit the
# file there, and run that command: `helen.py check` fails on an edit here.
"""Drop the body of a heredoc that is only a commit message, for git_guard.py.

The git guard reads the whole command string, heredoc bodies included,
because a heredoc can be code (`bash <<'EOF'`, `python3 - <<'EOF'`). A
commit message can quote a git command that discards work, to say what the
commit fixes. The guard would read the quote as that command, and deny the
commit, because the tree is dirty when somebody commits.

This module removes a heredoc's body and its terminator line only when the line
that opens it is one of the commands below and nothing else, so the body
can only become a commit message:

    git [-C <path>] commit [<args>] (-F -|--file=-|--file -) [<args>] <<'WORD'
    <a command of the setting `message-commands`> [<args>] <<'WORD'

The delimiter must be quoted (`'WORD'` or `"WORD"`): with a bare WORD the
shell still expands `$(...)` and backticks in the body, so it is not data.

The line may not hold `|`, `;`, `&`, `(`, `)`, `$(`, a backtick or a
second `<<`, and the line before it may not end with a backslash, so the
body can only go to that one command. The one exception is a
`|| exit` or `|| exit N` right after the delimiter, which only stops the
call when the commit fails. The terminator must be a
line of WORD alone (tabs allowed before it with `<<-`). Without such a
line the shell reads to the end of the command, and the module leaves the
command unchanged. The module copies every other heredoc, and every other
line, as written, so the guard reads them as before.

Usage: heredoc_data.py < command   prints the command on stdout.
"""
import re
import sys

WORD = r"(?P<quote>['\"])(?P<word>[A-Za-z_][A-Za-z0-9_]*)(?P=quote)"
# `|| exit [N]` after the delimiter stops the call when the commit fails. It runs
# nothing that the body reaches.
EXIT_TAIL = r"(?:[ \t]*\|\|[ \t]*exit(?:[ \t]+[0-9]+)?)?"
OPENER = re.compile(rf"<<(?P<dash>-?)[ \t]*{WORD}{EXIT_TAIL}[ \t]*$")
PLAIN_ARG = r"[ \t]+[^ \t|;&()`<>$]+"
# Commands of this repository that read a commit message from their input and never run
# it, such as "just commit".
MESSAGE_COMMANDS = []
MESSAGE_READERS = (
    *(re.compile(r"^[ \t]*" + r"[ \t]+".join(map(re.escape, command.split()))
                 + rf"(?:{PLAIN_ARG})*[ \t]*$") for command in MESSAGE_COMMANDS),
    re.compile(rf"^[ \t]*git(?:[ \t]+-C[ \t]+[^ \t|;&()`<>$]+)?[ \t]+commit"
               rf"(?:{PLAIN_ARG})*?(?:[ \t]+-F[ \t]+-|[ \t]+--file=-|[ \t]+--file[ \t]+-)"
               rf"(?:{PLAIN_ARG})*[ \t]*$"),
)
UNSAFE = re.compile(r"[|;&()`]|\$\(")


def message_heredoc(line):
    """(terminator word, tabs allowed before it) when `line` opens a
    heredoc that only a commit-message reader reads, else None."""
    if line.count("<<") != 1:
        return None
    opener = OPENER.search(line)
    if opener is None:
        return None
    head = line[:opener.start()]
    if UNSAFE.search(head):
        return None
    if not any(reader.match(head) for reader in MESSAGE_READERS):
        return None
    return opener.group("word"), bool(opener.group("dash"))


def strip(command):
    """`command` with each commit-message heredoc's body and terminator
    removed; unchanged when there is none or one is unterminated."""
    lines = command.split("\n")
    out = []
    index = 0
    while index < len(lines):
        line = lines[index]
        out.append(line)
        index += 1
        goes_on = len(out) > 1 and out[-2].endswith("\\")
        found = None if goes_on else message_heredoc(line)
        if found is None:
            continue
        word, tabs_allowed = found
        end = index
        while end < len(lines):
            candidate = lines[end].lstrip("\t") if tabs_allowed else lines[end]
            if candidate == word:
                break
            end += 1
        if end == len(lines):
            return command
        index = end + 1
    return "\n".join(out)


if __name__ == "__main__":
    sys.stdout.write(strip(sys.stdin.read()))
