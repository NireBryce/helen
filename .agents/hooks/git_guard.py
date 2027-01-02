#!/usr/bin/env python3
# Written by `helen.py hooks sync` from this repository's managed-files/hooks/. Edit the
# file there, and run that command: `helen.py check` fails on an edit here.
"""Decide about one shell command, for git-guard-pretooluse.sh, whose header says what the
hook stops and what it asks about.

  git_guard.py < input of a PreToolUse hook     prints the answer of the hook, or nothing

It reads the command as the shell does: quotes, escapes, comments, heredocs, separators
(`read_commands`). It does not run any part of it. Then it goes through three steps:

1. SORT each command (`Line`). A word is certain when its text is what the program gets,
   which is not so for a variable or a glob.
   - The script checks a git command whose words are certain word by word.
   - It treats a command that only prints or searches, such as `grep` or `echo`, as data:
     git in its words is no git command. When the same command line also has something
     that could run the data, such as `| bash`, it reads the data as code after all.
   - Every other command, such as `bash -c "..."`, `xargs` or a script, can do anything.
     The script searches its text for git commands (`read_text`), and never counts them as
     certain. That search cannot tell where a quoted word ends, so `shell_steps` also
     reads the text as the shell does, to find the git commands with a word that is empty
     or has a space.

2. FOLLOW the git commands in their order (`Walk`), with the folder of each. For one that
   discards something, `git status` says whether there is something to lose:
   - When there is, the answer is a deny that lists the paths. It is not an ask, because an
     ask has no effect under `--permission-mode auto`, and a deny reaches the agent in every
     mode.
   - When there is not, and the script understands every command, it gives no answer.
   - When the script cannot be sure, the answer is an ask. It cannot be sure with a folder in
     a variable, a subshell, a loop, a pipe, a redirect, or an unknown program beside the git
     command.
   `git status` describes the tree from before the command runs (§22 in helen's lessons). So
   `Walk` also counts the files of a stash that the same command restores first, and it
   judges a `reset` after a `switch` by the commits of the branch that was switched to.

3. ASK about the commands that `git status` cannot judge (`ASKS`), such as a forced push.
   The ask gives every reason, because the person sees only the text of the ask.

Before these steps it denies a `git remote set-url` that does not name its repository with
a full path (`unnamed_repository`), whatever the state of the tree (§30 in helen's lessons).
When the `set-url` is only in the text of another program, the script asks instead, after
step 2, and adds the reasons of step 3.

A deny wins over an ask. `stash push` is neither denied nor asked about, because it moves work
and does not drop it. Neither is `checkout <word>` when the word is a commit, because git then
carries local changes over, or refuses.

The script also has to run with an old Python, such as the 3.9 of macOS, because a guard that
does not start checks nothing.
"""
import json
import os
import re
import signal
import subprocess
import sys
import time

TRUNKS = "main experimental".split()
# Claude Code stops the hook after the seconds in its settings, and then runs the command
# without a check (§23 in helen's lessons). So after this many seconds the guard stops
# calling git, and asks.
TIME_LIMIT = 20
# The program that runs the hook stops it after 30 seconds, and then runs the command without
# an answer. So an alarm makes the script answer after this many seconds.
ANSWER_LIMIT = 25
SHOWN = 20
# When one of these is set, git acts on the repository that it names, and not on the one of
# the folder.
REPOSITORY_VARIABLES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")


class Unsure(Exception):
    """Why the guard cannot say what a command would do."""


# ---- reading a command as the shell does --------------------------------

class Word:
    """A word as the program gets it. `sure` is false when only the shell knows the text, as
    for a variable or a glob."""

    def __init__(self, text, sure=True):
        self.text, self.sure = text, sure


class Command:
    """One command of a line, with what is around it."""

    def __init__(self):
        self.words = []
        self.raw = ""           # its text, with the quotes and without a heredoc
        self.data = []          # what it reads: the text of heredocs and `<<<`
        self.parts = {}         # {the text of a heredoc in `code`: what the shell runs in it}
        self.code = []          # what the shell runs for it: `$(...)`, `<(...)`
        self.substituted = []   # those of `code` that are certain to be commands
        self.decoded = []       # the texts in `$'...'`, without the escapes
        self.redirected = False
        self.written = []       # the targets of its `>` redirects
        self.feeds_output = False       # whether it has a `>(...)`
        self.in_piped_group = False     # `{ ...; } | sh`
        self.piped = False      # whether the next command reads what it prints
        self.alone = True       # false in a pipe, a group, a loop or the background


OPERATOR = re.compile(r"&&|\|\||;;&?|;&|\|&|[;|()\n]|&(?!>)")
# A number or `{name}` in front of a redirect sign names the file descriptor that is redirected.
REDIRECT = re.compile(r"&>>?|(?:\d+|\{[A-Za-z_]\w*\})?(?:<<<|<<-?|<>|<&|>>|>\||>&|<(?!\()|>(?!\())")
# Words of the shell that come before a command, or around several commands.
RESERVED = {"{", "}", "!", "if", "then", "elif", "else", "fi", "while", "until", "do", "done"}
BRACES = re.compile(r"\{[^{}]*(?:,|\.\.)[^{}]*\}")
ASSIGNMENT = re.compile(r"[A-Za-z_]\w*(?:\[[^\]]*\])?\+?=")


def heredoc(text, position, end, tabs):
    """(the lines of a heredoc as one text, the place after the line that ends it)."""
    lines = []
    while position < len(text):
        stop = text.find("\n", position)
        stop = len(text) if stop < 0 else stop
        line = text[position:stop]
        line, position = line.lstrip("\t") if tabs else line, stop + 1
        if line == end:
            return "\n".join(lines), min(position, len(text))
        lines.append(line)
    raise Unsure("cannot find where a heredoc ends")


QUOTED_TEXT = re.compile(
    r"\$\(\s*cat\s+<<(-?)[ \t]*(?:'(\w+)'|\"(\w+)\"|\\(\w+))[ \t]*\n")


def quoted_text(text, position):
    """(the text, the place after it) of a `$(cat <<'EOF' ... EOF )`, or None when it is
    something else. Inside double quotes, such a substitution stands for its text only, as in
    the message of a commit."""
    opener = QUOTED_TEXT.match(text, position)
    if not opener:
        return None
    body, position = heredoc(text, opener.end(), opener[2] or opener[3] or opener[4],
                             opener[1])
    closed = re.compile(r"\s*\)").match(text, position)
    return (body.rstrip("\n"), closed.end()) if closed else None


def after_single_quote(text, position):
    """The place after the quote that ends the quoted part at `position`. In `$'...'` a
    backslash protects a quote."""
    escapes = text[max(0, position - 2):position] == "$'"
    while position < len(text):
        if text[position] == "'":
            return position + 1
        position += 2 if escapes and text[position] == "\\" else 1
    raise Unsure("cannot find where a quote ends")


ESCAPES = {"a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n", "r": "\r",
           "t": "\t", "v": "\v"}
ESCAPE = re.compile(r"\\(?:([0-7]{1,3})|x([0-9a-fA-F]{1,2})|u([0-9a-fA-F]{1,4})"
                    r"|U([0-9a-fA-F]{1,8})|c(.)|(.))", re.S)


def unescaped(text):
    """What `$'...'` stands for, as "ANSI-C Quoting" in the manual of bash says."""
    def sign(match):
        octal, control, other = match[1], match[5], match[6]
        number = int(octal, 8) & 255 if octal else int(match[2] or match[3] or match[4] or "0", 16)
        if control or other:
            return chr(ord(control) & 31) if control else ESCAPES.get(
                other, other if other in "\\'\"?" else match[0])
        if (octal or match[2]) and number > 127:
            return chr(0xDC00 + number)     # one byte, as Python keeps it in a name of a file
        return chr(number) if number <= sys.maxunicode and not 0xD800 <= number < 0xE000 else "?"
    # Several bytes can be one character, and bash ends the text at a NUL.
    return ESCAPE.sub(sign, text).partition("\0")[0].encode(
        errors="surrogateescape").decode(errors="surrogateescape")


def closing(text, position, closer):
    """The place after the `)` or `}` that closes what is open at `position`."""
    opener = {")": "(", "}": "{"}[closer]
    depth = 1
    while position < len(text):
        sign = text[position]
        if sign == "\\":
            position += 1
        elif sign == "'":
            position = after_single_quote(text, position + 1) - 1
        elif sign == '"':
            position = after_double_quote(text, position + 1) - 1
        elif sign == opener:
            depth += 1
        elif sign == closer:
            depth -= 1
            if not depth:
                return position + 1
        position += 1
    raise Unsure("cannot find where a part of it ends")


def after_double_quote(text, position):
    while position < len(text):
        if text[position] == "\\":
            position += 1
        elif text[position] == '"':
            return position + 1
        elif text.startswith("$(", position):
            position = closing(text, position + 2, ")") - 1
        position += 1
    raise Unsure("cannot find where a quote ends")


def commands_of(inner):
    """The commands of what a `$(...)` holds. In `$((...))`, where the inner `(` closes at the
    end, it is arithmetic, and only the substitutions in it are commands."""
    if inner.startswith("(") and closing(inner, 1, ")") == len(inner):
        return substitutions(inner[1:-1])
    return [inner]


def substitutions(text):
    """What is in each `$(...)` and pair of backticks of a heredoc. The rest is only text."""
    found, position = [], 0
    try:
        while position < len(text):
            if text[position] == "\\":
                position += 2
            elif text.startswith("$(", position):
                end = closing(text, position + 2, ")")
                found.append(text[position + 2:end - 1])
                position = end
            elif text[position] == "`":
                end = text.index("`", position + 1)
                found.append(text[position + 1:end])
                position = end + 1
            else:
                position += 1
    except (Unsure, ValueError):
        return [text]
    return found


class Reader:
    """Splits a text into commands. It raises Unsure when the text has no end where the
    shell would look for one."""
    # A repository's own guards can inherit from this class. A new attribute or method here
    # breaks a subclass that uses its name for something else, so choose a specific name.

    until = float("inf")        # no text is read again after this; `decide` sets it

    def __init__(self, text):
        self.text, self.position = text, 0
        self.commands, self.command, self.start = [], Command(), 0
        self.heredocs = []      # (command, the word that ends it, tabs allowed, quoted)
        self.open_groups, self.last_group = [], 0  # starts of the open and last ended group
        self.grouped = False    # whether the text has a `(`, a loop or a condition

    def read(self):
        text = self.text
        while self.position < len(text):
            operator = OPERATOR.match(text, self.position)
            redirect = REDIRECT.match(text, self.position)
            if text.startswith("\\\n", self.position):
                self.position += 2
            elif text[self.position] in " \t\r":
                self.position += 1
            elif text[self.position] == "#":
                end = text.find("\n", self.position)
                self.finish("")
                self.position = self.start = len(text) if end < 0 else end
            elif redirect:
                self.redirect(redirect[0])
            elif operator:
                self.finish(operator[0])
                self.position = self.start = operator.end()
                if operator[0] == "\n":
                    self.read_heredocs()
            else:
                self.add(self.word())
        self.finish("")
        if self.heredocs:
            raise Unsure("cannot find where a heredoc ends")
        for command in self.commands:
            command.alone = command.alone and not self.grouped
        return self.commands

    def finish(self, operator):
        """End the command that is being read, at an operator."""
        command = self.command
        # A backslash that only joins the operator to this line is no part of the command.
        command.raw = re.sub(r"(?<!\\)((?:\\\\)*)\\$", r"\1",
                             self.text[self.start:self.position].strip()).rstrip()
        if operator in ("(", ")", ";;", ";&", ";;&"):
            self.grouped = True
        joined = operator in ("|", "|&", "||", "&")
        if command.words or command.redirected:
            command.alone = command.alone and not joined
            self.commands.append(command)
        command.piped = operator in ("|", "|&")
        if command.piped and not command.words:
            # The end of a group or a loop: each command in it can print into the pipe.
            for before in self.commands[self.last_group:]:
                before.in_piped_group = True
        self.group(operator)
        self.command = Command()
        self.command.alone = not joined

    def add(self, word):
        words = self.command.words
        if not words and word.sure and word.text in RESERVED:
            self.grouped = True
            self.start = self.position
            self.group(word.text)
            return
        if not words and word.sure and word.text in ("for", "case", "select"):
            self.group(word.text)
        words.append(word)

    def group(self, sign):
        """Remember where a group or a loop starts and ends."""
        if sign in ("(", "{", "for", "while", "until", "if", "case", "select"):
            self.open_groups.append(len(self.commands))
        elif sign in (")", "}", "done", "fi", "esac"):
            self.last_group = self.open_groups.pop() if self.open_groups else 0

    def redirect(self, sign):
        command = self.command
        command.redirected = True
        self.position += len(sign)
        while self.text[self.position:self.position + 1] in (" ", "\t"):
            self.position += 1
        start = self.position
        target = self.word()
        sign = re.sub(r"^(?:\d+|\{\w+\})", "", sign)
        if ">" in sign and sign != "<<<":
            command.written.append(target.text)
        if sign == "<<<":
            command.data.append(target.text)
        elif sign in ("<<", "<<-"):
            quoted = bool(re.search(r"[\\'\"]", self.text[start:self.position]))
            self.heredocs.append((command, target.text, sign == "<<-", quoted))

    def read_heredocs(self):
        for command, end, tabs, quoted in self.heredocs:
            body, self.position = heredoc(self.text, self.position, end, tabs)
            command.data.append(body)
            # When the word that ends the heredoc has no quotes, the shell runs each `$(...)`
            # in the body.
            if not quoted and re.search(r"\$\(|`", body):
                command.code.append(body)
                command.parts[body] = substitutions(body)
                command.substituted += command.parts[body]
        self.heredocs, self.start = [], self.position

    def word(self):
        """The next word."""
        text, start = self.text, self.position
        found, bare, sure = [], [], True        # `bare`: not in quotes
        while self.position < len(text):
            sign = text[self.position]
            if text.startswith(("<(", ">("), self.position):
                self.command.feeds_output |= sign == ">"
                self.position += 1
                self.substitution()
                sure = False
            elif sign in " \t\r\n;&|()<>":
                break
            elif sign == "\\":
                if text.startswith("\\\n", self.position):
                    self.position += 2
                    continue
                found.append(text[self.position + 1:self.position + 2])
                bare.append("_")
                self.position += 2
            elif sign == "'":
                end = after_single_quote(text, self.position + 1)
                found.append(text[self.position + 1:end - 1])
                bare.append("_")
                self.position = end
            elif text.startswith("$'", self.position):
                end = after_single_quote(text, self.position + 2)
                found.append(unescaped(text[self.position + 2:end - 1]))
                self.command.decoded.append(found[-1])
                bare.append("_")
                self.position, sure = end, False
            elif text.startswith('$"', self.position):
                # `$"..."` is the text translated into the language of the user.
                self.position, sure = self.position + 1, False
            elif sign == '"':
                part, certain = self.double_quoted()
                found.append(part)
                bare.append("_")
                sure = sure and certain
            elif sign in "$`":
                part, certain = self.expansion()
                found.append(part)
                bare.append("_")
                sure = sure and certain
            else:
                found.append(sign)
                bare.append(sign)
                self.position += 1
        if self.position == start:
            # A redirect without a target, or a `)` where a word has to be.
            raise Unsure("cannot read it as a shell command")
        value, unquoted = "".join(found), "".join(bare)
        if unquoted == "~" or unquoted.startswith("~/"):
            value = os.path.expanduser("~") + value[1:]
        elif unquoted.startswith("~"):
            sure = False
        if BRACES.search(unquoted) or (re.search(r"[*?\[]", unquoted) and unquoted != "["):
            sure = False
        return Word(value, sure)

    def double_quoted(self):
        """(the text, whether it is certain) of a part in double quotes."""
        text, found, sure = self.text, [], True
        self.position += 1
        while self.position < len(text):
            sign = text[self.position]
            message = quoted_text(text, self.position) if sign == "$" else None
            if sign == '"':
                self.position += 1
                return "".join(found), sure
            if sign == "\\" and text[self.position + 1:self.position + 2] in tuple('"\\$`\n'):
                following = text[self.position + 1]
                found.append("" if following == "\n" else following)
                self.position += 2
            elif message:
                part, self.position = message
                found.append(part)
            elif sign in "$`":
                part, certain = self.expansion()
                found.append(part)
                sure = sure and certain
            else:
                found.append(sign)
                self.position += 1
        raise Unsure("cannot find where a quote ends")

    def expansion(self):
        """(the text as it is written, whether it stands for itself) of a `$` or a backtick."""
        text, start = self.text, self.position
        if text[start] == "`":
            end = start + 1
            while text[end:end + 1] not in ("`", ""):
                end += 2 if text[end] == "\\" else 1
            if end >= len(text):
                raise Unsure("cannot find where a part of it ends")
            self.command.code.append(text[start + 1:end])
            # The shell takes these backslashes out before it reads the commands.
            self.command.substituted.append(re.sub(r"\\([`$\\])", r"\1", text[start + 1:end]))
            self.position = end + 1
        elif text.startswith("$(", start):
            self.position += 1
            self.substitution()
            # `substitution` took it for one command, and it can be arithmetic.
            self.command.substituted[-1:] = commands_of(self.command.substituted[-1])
        elif text.startswith("${", start):
            self.position = closing(text, start + 2, "}")
            self.command.code.append(text[start + 2:self.position - 1])
            inner = self.command.code[-1]
            self.command.substituted += substitutions(inner)
            self.command.substituted += [
                inner[found.end():closing(inner, found.end(), ")") - 1]
                for found in re.finditer(r"[<>]\(", inner)]
        else:
            name = re.compile(r"\$(?:\w+|[@*#?$!-]|(?=['\"]))").match(text, start)
            self.position = name.end() if name else start + 1
            return text[start:self.position], not name
        return text[start:self.position], False

    def substitution(self):
        """Skip a `(...)`, and keep what is in it as code."""
        end = closing(self.text, self.position + 1, ")")
        self.command.code.append(self.text[self.position + 1:end - 1])
        self.command.substituted.append(self.command.code[-1])
        self.position = end


def read_commands(text):
    return Reader(text).read()


# ---- git commands --------------------------------------------------------

class Git:
    """One git command: the folder of `-C` or None, the other options before the
    subcommand, the subcommand, and its words."""

    def __init__(self, words, sure=True, quoted=False):
        self.folder, self.options, self.sure = None, [], sure
        self.quoted = quoted        # found in a text read with its quotes
        position = 0
        while position < len(words) and words[position].text.startswith("-"):
            option = words[position]
            position += 1
            if option.text in ("-C", "-c", "--git-dir", "--work-tree", "--namespace",
                               "--exec-path", "--super-prefix", "--config-env"):
                value = words[position] if position < len(words) else Word("", False)
                position += 1
                if option.text == "-C" and self.folder is None and not self.options:
                    self.folder = value
                    continue
                self.options.append(value)
            self.options.append(option)
        self.name = words[position].text if position < len(words) else ""
        self.words = words[position + 1:]
        self.args = [word.text for word in self.words]
        self.shown = " ".join(["git", *(word.text for word in words)])

    def plain(self):
        """Whether each word is certain, and there is no option but one `-C`."""
        return self.sure and not self.options and all(
            word.sure for word in [*self.words, self.folder or Word("")]) \
            and bool(re.fullmatch(r"[a-z][a-z-]*", self.name))

    def flags(self):
        """The options of the subcommand, which end at `--`."""
        end = self.args.index("--") if "--" in self.args else len(self.args)
        return [arg for arg in self.args[:end] if arg.startswith("-") and arg != "-"]

    def has(self, letters="", *names):
        """Whether one of the options is there: a letter, alone or in a group such as
        `-fd`, or a name. git takes the start of a long name too."""
        for flag in self.flags():
            if flag.startswith("--"):
                given = flag.split("=")[0]
                if any(name == given or name.startswith(given) for name in names):
                    return True
            elif any(letter in flag[1:] for letter in letters):
                return True
        return False


def is_forced(git):
    """-f or --force. --force-with-lease and --force-if-includes are other options: they
    refuse to overwrite what this clone has not seen."""
    # In a group of letters such as `-bfix`, what follows `b` is the name of the new branch.
    return any(flag == "--force" or (
        "--force".startswith(flag) and len(flag) > 2 and git.name != "push")
        or (not flag.startswith("--") and "f" in re.split("[bBcC]", flag[1:])[0])
        for flag in git.flags())


def operands(git, with_value=()):
    """(the words before `--`, those after it, whether a `--` is there) without options and
    without the values of the options in `with_value`."""
    before, position = [], 0
    while position < len(git.words):
        word = git.words[position]
        position += 1
        if word.text == "--":
            return before, git.words[position:], True
        if word.text in with_value:
            position += 1
        elif not word.text.startswith("-") or word.text == "-":
            before.append(word)
    return before, [], False


def one_operand(git):
    """The one word that is not an option, or "". When there are more words, or a word comes
    after a `--`, those words are paths."""
    before, after, _ = operands(git)
    return before[0].text if len(before) == 1 and not after else ""


# ---- which work a git command discards ----------------------------------

class Discard:
    """What a git command would overwrite or delete. `lost` says which lines of the status
    count: "tracked", "untracked", "ignored" (with the untracked ones), "only ignored", or
    "any" for whatever is at the paths. `paths` are the words that name them, or None for
    the whole tree."""

    def __init__(self, lost, paths=None, source=None, side=False, lone=False):
        self.lost, self.paths, self.source = lost, paths, source
        self.side = side        # whether it takes one side of a conflict
        self.lone = lone        # one word: a switch if it names a commit, else a path


def discard_of(git, folder):
    """The Discard of a git command, or None. `folder` is where it runs, or None."""
    find = {"reset": of_reset, "checkout": of_checkout, "switch": of_switch,
            "checkout-index": of_switch, "clean": of_clean, "restore": of_restore,
            "rm": of_rm, "mv": of_mv}.get(git.name)
    return find(git, folder) if find else None


def of_reset(git, _folder):
    # `--h` can be `--hard` or `--help`, so git refuses it.
    hard = any("--hard".startswith(flag) and len(flag) > 3 for flag in git.flags())
    return Discard("tracked") if hard else None


def of_switch(git, _folder):
    return Discard("tracked") if is_forced(git) or git.has("", "--discard-changes") else None


def of_checkout(git, _folder):
    if is_forced(git):
        return Discard("tracked")
    if git.has("bB", "--orphan"):
        return None             # a start point, and no paths
    before, after, dashes = operands(git, ("--pathspec-from-file",))
    side = "--ours" in git.args or "--theirs" in git.args
    if any(flag.startswith("--pathspec-from-file") for flag in git.flags()):
        return Discard("tracked", source=before[0] if before else None)
    if dashes and not after and not git.sure:
        return Discard("tracked")       # another program adds the paths, such as xargs
    if (dashes and after) or len(before) > 1:
        return Discard("tracked", [*before[1:], *after], before[0] if before else None, side)
    if side or git.has("p", "--patch") or any(
            flag.startswith("--conflict=") for flag in git.flags()):
        return Discard("tracked", before, side=side)
    return Discard("tracked", before, lone=True) if before and not dashes else None


def of_restore(git, _folder):
    """`git restore` writes files unless --staged is given without --worktree."""
    source, paths, staged, worktree, whole = None, [], False, False, False
    words = iter(git.words)
    for word in words:
        text = word.text
        if text == "--":
            paths += words
        elif text in ("--source", "--pathspec-from-file"):
            value = next(words, None)
            source, whole = (value, whole) if text == "--source" else (source, True)
        elif text.startswith("--source="):
            source = Word(text.split("=", 1)[1], word.sure)
        elif text.startswith("--"):
            staged, worktree = staged or text == "--staged", worktree or text == "--worktree"
            whole = whole or text.startswith("--pathspec-from-file=")
        elif text.startswith("-") and len(text) > 1:
            # In a group of letters, what follows `s` is the source.
            letters, has_source, value = text[1:].partition("s")
            staged, worktree = staged or "S" in letters, worktree or "W" in letters
            if has_source:
                source = Word(value, word.sure) if value else next(words, None)
        else:
            paths.append(word)
    if staged and not worktree:
        return None
    side = "--ours" in git.args or "--theirs" in git.args
    return Discard("tracked", None if whole else paths, source, side)


def of_rm(git, _folder):
    if not is_forced(git) or git.has("n") or "--cached" in git.args \
            or "--dry-run" in git.args:
        return None
    before, after, _ = operands(git, ("--pathspec-from-file",))
    whole = any(flag.startswith("--pathspec-from-file") for flag in git.flags())
    return Discard("tracked", None if whole else before + after)


def of_clean(git, _folder):
    allowed = any(option.text.lower() == "clean.requireforce=false" for option in git.options)
    if not (is_forced(git) or allowed) or git.has("n") or "--dry-run" in git.args:
        return None
    lost = "ignored" if git.has("x") else "only ignored" if git.has("X") else "untracked"
    before, after, _ = operands(git)
    # The guard does not work out which files a pattern of -e keeps, so then the whole tree counts.
    return Discard(lost, None if git.has("e", "--exclude") else before + after)


def of_mv(git, folder):
    """`git mv -f` replaces the files at the destination. The files that move keep their
    changes."""
    if not is_forced(git) or git.has("n") or "--dry-run" in git.args:
        return None
    before, after, _ = operands(git)
    *sources, target = before + after or [Word("")]
    if not sources:
        return None
    place = target.text.rstrip("/")
    if len(sources) > 1 or os.path.isdir(os.path.join(folder or "", place)):
        return Discard("any", [
            Word(place + "/" + os.path.basename(source.text.rstrip("/")),
                 source.sure and target.sure) for source in sources])
    return Discard("any", [Word(place, target.sure)])


def moved_branch(git):
    """The Word for the branch that a command would put on another commit, or None:
    `checkout -B`, `switch -C`, `worktree add -B`, `branch -f`, `branch -M|-C`, `update-ref refs/heads/...`."""
    if git.name in ("checkout", "switch") or (git.name == "worktree" and git.args[:1] == ["add"]):
        create, force = ("c", "C") if git.name == "switch" else ("b", "B")
        for position, word in enumerate(git.words):
            # The name can be a part of the word, as in `-Bname` and `--force-create=name`.
            # After `-b` or `-c`, the rest of the word is the name of a new branch.
            option, name = word.text, ""
            if option == "--":
                break               # the words after it are paths
            group = re.fullmatch(f"-(?:(?![{create}{force}])[a-zA-Z])*{force}(.*)", option)
            if group:
                name = group[1]
            elif git.name == "switch" and option.startswith("--"):
                option, _, name = option.partition("=")
                # `--force` is another option, and git takes the start of a long name.
                if not (option.startswith("--force-") and "--force-create".startswith(option)):
                    continue
            else:
                continue
            if name:
                return Word(name, word.sure)
            if position + 1 < len(git.words):
                return git.words[position + 1]
    elif git.name == "update-ref" and not git.has("d", "--delete", "--stdin"):
        for word in git.words:
            if word.text.startswith("refs/heads/"):
                return Word(word.text[len("refs/heads/"):], word.sure)
    elif git.name == "branch" and not git.has("dD", "--delete"):
        names, _, _ = operands(git, (
            "-u", "--set-upstream-to", "--contains", "--no-contains", "--merged",
            "--no-merged", "--points-at", "--sort", "--format"))
        moves = git.has("mMcC", "--move", "--copy")
        if names and (is_forced(git) or "f" in "".join(
                flag for flag in git.flags() if not flag.startswith("--"))
                or git.has("MC")):
            return names[-1 if moves else 0]
    return None


# ---- what to ask about ---------------------------------------------------

def deletes_on_remote(git):
    return git.name == "push" and (git.has("d", "--delete") or any(
        re.match(r"\+?:[A-Za-z]", arg) for arg in git.args))


# Each entry is (a test of a certain git command, patterns for a text that is no certain git
# command, the reason). The patterns are for git through a variable or in the text of another
# program, and all patterns of a list have to match. `reasons_to_ask` takes the reason of each
# entry that fits.
FORCE = r"(?:^|\s)(?:-[a-zA-Z]*f[a-zA-Z]*|--force)(?=\s|$)"
ASKS = (
    (lambda git: git.name == "read-tree" and git.has("u", "--update"),
     [r"\bgit\b.*\sread-tree\s(?:.*\s)?(?:-[a-zA-Z]*u[a-zA-Z]*|--update)(?=\s|$)"],
     "'git read-tree -u' writes the tree it reads into the working tree, overwriting "
     "uncommitted changes to the paths it updates. Confirm nothing uncommitted is about to "
     "be lost."),
    (lambda git: git.name == "push" and (
        is_forced(git) or any(arg.startswith("+") and len(arg) > 1 for arg in git.args)),
     [r"\bpush\b", FORCE + r"|\bpush\b.*\s['\"]?\+\S"],
     "This looks like a force push (--force, -f or a + before the refspec, not "
     "--force-with-lease) -- it can overwrite remote history and silently discard someone "
     "else's commits. Confirm this is intended, or use --force-with-lease so it fails "
     "instead of overwriting unseen work."),
    (lambda git: git.name == "push" and "--prune" in git.args,
     [r"\bpush\b.*\s--prune(?=\s|$)"],
     "'git push --prune' deletes every remote branch that has no local branch of the same "
     "name, also those of other people. Confirm that is really intended."),
    (lambda git: (git.name == "reflog" and git.args[:1] in (["expire"], ["delete"]))
     or (git.name == "gc" and any(arg.startswith("--prune=") for arg in git.args))
     or (git.name == "update-ref" and git.has("d", "--delete")),
     [r"\breflog\s+(?:expire|delete)\b|\bgc\b.*\s--prune=|\bupdate-ref\b.*\s(?:-d|--delete)\b"],
     "This deletes a ref, or the entries of the reflog or the objects that a lost commit "
     "could be brought back from. Confirm that nothing in them is needed."),
    (lambda git: git.name == "update-ref" and git.has("", "--stdin"),
     [r"\bupdate-ref\b.*\s--stdin\b"],
     "'git update-ref --stdin' can move or delete any ref, and the guard does not read its "
     "input. Confirm that nothing it names is needed."),
    (deletes_on_remote,
     [r"\bpush\b", r"--delete\b|(?:^|\s)-d(?=\s|$)|\s['\"]?:[A-Za-z]"],
     "This looks like it deletes a remote branch or tag. Confirm the ref is actually meant "
     "to go -- this is the routine post-merge cleanup step in the ship skill, but is "
     "otherwise hard to undo once someone else has fetched it."),
    (lambda git: git.name == "branch" and (
        git.has("D") or (git.has("d", "--delete") and git.has("f", "--force"))),
     [r"\bbranch\b", r"(?:^|\s)-[a-zA-Z]*D[a-zA-Z]*(?=\s|$)|"
                     r"\bbranch\b.*\s(?:-d|--delete)\b.*\s(?:-f|--force)\b|"
                     r"\bbranch\b.*\s(?:-f|--force)\b.*\s(?:-d|--delete)\b|\s-(?:df|fd)\b"],
     "'-D' force-deletes a branch even if it has commits not merged anywhere else -- unlike "
     "the plain '-d' the ship skill uses for its already-merged post-PR cleanup. Confirm the "
     "branch's commits are actually safe to lose."),
    (lambda git: git.name in ("filter-branch", "filter-repo"),
     [r"\b(?:filter-branch|filter-repo)\b"],
     "This rewrites repository history wholesale. Confirm this is really intended -- it "
     "changes commit hashes for everything downstream and can't be undone once pushed."),
    (lambda git: git.name == "stash" and git.args[:1] in (["drop"], ["clear"]),
     [r"\bstash\b", r"\b(?:drop|clear)\b"],
     "This permanently discards stashed changes with no undo. Confirm the stash isn't still "
     "needed."),
    # When the restore would discard a change, `git status` has led to a deny already. A dot
    # asks with --staged too, which only unstages, because one ask too many does less harm
    # than one too few.
    (lambda git: git.name == "restore" and (
        "." in git.args or git.has("wW", "--worktree")
        or any(arg.startswith("--pathspec-from-file") for arg in git.args)),
     [r"\brestore(?=\s|$)", r"(?:^|\s)(?:--worktree|-[wW]|--pathspec-from-file)(?=[\s=]|$)|"
                            r"\brestore\s(?:.*\s)?\.(?=\s|$)"],
     "'git restore' onto the working tree discards uncommitted changes with no undo -- the "
     "modern spelling of 'git checkout -- .', which this hook also catches. Confirm nothing "
     "uncommitted is about to be lost ('--staged .' only unstages but trips too; '--staged "
     "<file>' without a dot does not trip)."),
    (lambda git: git.name == "worktree" and git.args[:1] == ["remove"] and is_forced(git),
     [r"\bworktree(?=\s|$)", r"\bremove(?=\s|$)", FORCE],
     "'git worktree remove --force' deletes a worktree even when it holds uncommitted or "
     "unpushed changes -- plain 'remove' refuses those. Confirm the worktree has nothing "
     "unsaved (this is also the use-a-worktree skill's documented cleanup step, so it's "
     "expected then)."),
    (lambda git: git.name == "push" and git.has("", "--mirror"),
     [r"\bpush\b", r"(?:^|\s)--mirror(?=\s|$)"],
     "'git push --mirror' makes the remote exactly match local -- it deletes every remote "
     "branch and tag that does not exist locally, not just the refs named. Confirm that is "
     "really intended."),
)


def unnamed_repository(git):
    """Whether a command gives a remote a new URL without a full path to the repository. A
    `cd` before it does not count, because the command alone, pasted into another terminal,
    changes the repository of that terminal."""
    words = [arg for arg in git.args if not arg.startswith("-")]
    if git.name != "remote" or words[:1] != ["set-url"]:
        return False
    given = [git.folder] if git.folder else []
    # In `git.options`, the value of an option comes before the option.
    given += [value for value, option in zip(git.options, git.options[1:])
              if option.text in ("-C", "--git-dir")]
    given += [Word(option.text.split("=", 1)[1], option.sure) for option in git.options
              if option.text.startswith("--git-dir=")]
    return not any(word.sure and word.text.startswith(("/", "~/")) for word in given)


UNNAMED = (
    "'git remote set-url' changes the repository of the folder that it runs in, and git "
    "prints nothing. In the wrong folder, the next push goes to another project. Write the "
    "repository into the command, with its full path and no variable: git -C /full/path "
    "remote set-url <name> <url>. Write it like this in a reply to the user too.")


# ---- sorting the commands -------------------------------------------------

# Programs that print or search, and run nothing that they are given.
DATA_PROGRAMS = {"[", "basename", "cat", "cmp", "cut", "date", "diff", "dirname", "echo",
                 "egrep", "false", "fgrep", "file", "grep", "head", "jq", "ls", "printf",
                 "pwd", "readlink", "realpath", "rg", "stat", "tail", "tee", "test", "tr",
                 "true", "uniq", "wc"}
GH_DATA = {"create", "comment", "edit", "view", "list", "close", "diff", "review", "checks"}
# Subcommands of git whose words are messages, patterns and names. The others can take a
# command, such as `rebase --exec` or `submodule foreach`.
GIT_DATA = {"add", "blame", "branch", "cherry-pick", "commit", "describe", "diff", "fetch",
            "grep", "log", "ls-files", "merge", "notes", "push", "rev-list", "rev-parse",
            "revert", "shortlog", "show", "stash", "status", "tag"}


def is_data(command):
    """Whether a command only prints or searches."""
    words = [word.text for word in command.words]
    if not command.words[0].sure:
        return False
    if words[0] == "gh":
        return words[1:2] == ["api"] or (words[1:2] in (["pr"], ["issue"], ["release"])
                                         and words[2:3] and words[2] in GH_DATA)
    if words[0] == "rg" and any(word.startswith(("--pre", "--hostname-bin"))
                                for word in words):
        return False
    return words[0] in DATA_PROGRAMS


SEPARATORS = re.compile(r"&&|\|\||[;|\n]")


def git_in_text(before, *with_value):
    """A pattern for a git command in a text. `with_value` are the options that can have a
    value after a space. A value that starts with a hyphen counts as an option, because a
    regular expression that can read a text in two ways takes too long on a long text."""
    after_one = "|".join(rf"(?<=\s{option})" for option in with_value)
    return re.compile(rf"(?:^|{before})git((?:\s+-\S+|(?:{after_one})\s+[^-\s]\S*)*"
                      r"\s+[a-z][^;&|()<>]*)")


GIT_IN_TEXT = git_in_text(r"[^\w-]", "-C", "-c")
# This pattern is only for `git remote set-url`. It knows more options, and does not match the
# end of a name such as `.git`.
URL_IN_TEXT = git_in_text(r"[^\w.-]", "-C", "-c", "--git-dir", "--work-tree", "--namespace",
                          "--config-env")
JOINED = re.compile(r"(?<!\\)((?:\\\\)*)\\\n")
CD_IN_TEXT = re.compile(r"cd(?:\s+(.*))?$")
LITERAL = re.compile(r"[\w./:@=+,^%~-]+")


def read_text(text):
    """The `cd` and git commands in a text that can be code of any language. None of them
    is certain."""
    for part in SEPARATORS.split(text):
        part = part.strip()
        folder = CD_IN_TEXT.match(part)
        if folder:
            yield "cd", text_words(folder[1] or "")
            continue
        for match in GIT_IN_TEXT.finditer(part):
            yield "git", Git(text_words(match[1]), sure=False)


def urls_in_text(text):
    """The git commands in a text, to look for `remote set-url`. The shell joins a line that
    ends with a backslash with the next one. This reads the text in both ways, because a
    second git command would become an argument of the first in a joined line."""
    for part in SEPARATORS.split(text + "\n" + JOINED.sub(r"\1 ", text)):
        for match in URL_IN_TEXT.finditer(part):
            yield Git(text_words(match[1]), sure=False)


def text_words(text):
    words = [word.strip("'\"") for word in text.split()]
    return [Word(word, bool(LITERAL.fullmatch(word))) for word in words if word]


# The guard looks at this many words `git` in one command at most, because for each one it
# reads the rest of the command.
MOST_GITS = 50
# The guard goes on after a line that it cannot read this many times at most, because each time
# it reads the rest of the text.
MOST_STARTS = 100
# Seconds after which the guard does not start to read a text again.
READ_LIMIT = 6
# These programs can run a word that they get as shell code.
SHELLS = {"sh", "bash", "dash", "ksh", "zsh", "fish", "eval", "source", "su", "ssh", "watch"}
# These programs start the program that comes after them and their options. The letters of each
# one are its options that take the next word as their value.
STARTERS = {"sudo": "CDghpRrTtUu", "doas": "Cu", "env": "Cu", "command": "", "exec": "a",
            "nohup": "", "time": "fo", "timeout": "ks", "nice": "n", "ionice": "cnpPu",
            "stdbuf": "eio", "setsid": "", "xargs": "adEILnPs", "builtin": ""}
EXEC = ("-exec", "-execdir", "-ok", "-okdir")
# LOSES has the subcommands that can lose something. LOSES_WITH has those that can lose
# something only with one of the options in LOSING.
LOSES = (r"(?:reset|restore|clean|checkout|checkout-index|read-tree|update-ref|reflog|filter-\w+|"
         r"stash\s+(?:drop|clear|pop)|remote\s+set-url)\b")
LOSES_WITH = r"(?:push|branch|switch|rm|mv|worktree|gc)\b"
LOSING = re.compile(r"\s(?:-\w*[BDfMC]|--(?:force|del|mirror|prune|discard)|[+:]\w|remove\b)")
# WRITTEN finds those subcommands after `git` and its options, in a line that the guard cannot
# read.
WRITTEN = re.compile(r"\bgit(?:\s+-\S+(?:\s+(?:'[^']*'|\"[^\"]*\"))?)*\s+(?:(" + LOSES + ")|"
                     + LOSES_WITH + ")")
# The guard looks at this many characters of such a line at most.
MOST_OF_A_LINE = 2000
TOO_LONG = "found the command too long to check in time"
NOT_READ = "could not read all of the command"


def can_lose(text):
    """Whether the words of a command have a subcommand that can lose something."""
    return bool(re.search(r"\b" + LOSES, text)
                or (re.search(r"\b" + LOSES_WITH, text) and LOSING.search(text)))


def needs_reading(text):
    """Whether a line has a git command that can lose something, with a word that is empty or
    has a space, which `read_text` cannot follow."""
    for line in text.replace("\\\n", " ").split("\n"):
        # A quote in a quoted text inside another is written as several characters, such as
        # `'"'"'`.
        line = re.sub(r"['\"\\]{3,}", "'", line)
        found = WRITTEN.search(line[:MOST_OF_A_LINE])
        if not found or not (found[1] or LOSING.search(line, found.start())):
            continue
        rest = line[found.start():]
        if "\\ " in rest or any(not word[1:-1] or re.search(r"\s", word)
                                for word in re.findall(r"'[^']*'|\"[^\"]*\"", rest)):
            return True
    return False


def readable_commands(text):
    """(the commands in a text that can be read, whether the guard got to its end). A shell
    runs the lines before the one that it cannot read, and a text can be code of another
    language, so the function goes on after such a line."""
    found, complete = [], True
    for _ in range(MOST_STARTS):
        if time.monotonic() > Reader.until:
            break
        reader = Reader(text)
        try:
            return found + reader.read(), complete
        except Unsure:
            found += reader.commands
        # `reader.start` is 0 when the command that cannot be read is at the start of the text.
        # Then the first line is skipped, so look in it here.
        start = reader.start or text.find("\n") + 1 or len(text)
        if not reader.start:
            complete = complete and not needs_reading(text[:start])
        text = text[start:]
        if not text:
            return found, complete
    return found, complete and not needs_reading(text)


def code_of(command):
    """What the shell runs for a command, without the rest of a heredoc."""
    return [part for code in command.code for part in command.parts.get(code, [code])]


def feeds_a_program(commands, kinds, position):
    """Whether a later command of the same pipe can run what this one prints."""
    if commands[position].in_piped_group and "other" in kinds[position + 1:]:
        return True
    while commands[position].piped and position + 1 < len(commands):
        position += 1
        if kinds[position] == "other":
            return True
    return False


# Subcommands and options of git that run no program which the line names. The list is of
# what is harmless, so that a command which is not on it counts as able to run a written file.
HARMLESS = GIT_DATA | {"cat-file", "checkout", "for-each-ref", "ls-tree", "merge-base", "mv",
                       "reflog", "reset", "restore", "rm", "show-ref", "switch", "symbolic-ref"}
HARMLESS_OPTIONS = {"--bare", "--git-dir", "--literal-pathspecs", "--no-optional-locks",
                    "--no-pager", "--work-tree", "-C", "-P"}


def only_lists(git):
    """Whether it is a `remote` or `worktree` command that only prints what there is."""
    words = [arg for arg in git.args if not arg.startswith("-")]
    return (git.name == "remote" and words[:1] in ([], ["get-url"])) \
        or (git.name == "worktree" and words[:1] == ["list"])


def is_harmless(git):
    """Whether a git command is on the list, without an option that names a program."""
    if git.name not in HARMLESS and not only_lists(git) or any(
            option.text.startswith("-") and option.text.split("=")[0] not in HARMLESS_OPTIONS
            for option in git.options):
        return False
    names = PROGRAMS.get(git.name)
    return not (names and any(
        re.fullmatch(names, flag.split("=")[0])
        # In a group of letters such as `-nO`, `-O` names the pager of `grep`.
        or git.name == "grep" and re.match(r"-[^\WABCefm-]*O", flag)
        for flag in git.flags()))


# A file in these places can make git run it, so writing one counts when git runs later.
GIT_RUNS_FROM = re.compile(r"\.git\b|\.gitconfig\b|\bgit/config\b|\.husky\b|hooks")


def written_by(command, kind):
    """The words of a command that only prints or changes folder which can name a file or a
    folder that the line writes into."""
    words = [word.text for word in command.words]
    if kind == "cd":
        return words[1:]
    if kind != "data":
        return []
    # `tee [FILE]...` and `uniq [INPUT [OUTPUT]]` write a file that is one of their words,
    # as their `--help` says.
    return command.written + (words[1:] if words[:1] in (["tee"], ["uniq"]) else [])


def line_commands(commands, kinds, depth=3):
    """(command, kind, whether it is in a substitution) of each command of the line and of
    its substitutions. A substitution that cannot be read is one of kind "other"."""
    for command, kind in zip(commands, kinds):
        yield command, kind, False
        for text in command.substituted:
            try:
                inner = read_commands(text) if depth > 0 else None
            except Unsure:
                inner = None
            if inner is None:
                yield None, "other", True
                continue
            # `$(< file)` only reads the file: "Command Substitution" in the bash manual,
            # and seen with bash 5.3.
            inner_kinds = ["data" if not one.words and re.fullmatch(
                r"\s*<(?![<(])[^<>|]+", one.raw) else Line.kind_of(one) for one in inner]
            for one, its_kind, _ in line_commands(inner, inner_kinds, depth - 1):
                yield one, its_kind, True


def can_run_written_text(commands, kinds):
    """Whether something other than a program of its own can run what a heredoc of the line
    holds: a `>(...)`, a git command that is not harmless, a program in a substitution, or a
    file that git runs."""
    every = list(line_commands(commands, kinds))
    gits = [Git(command.words[1:]) for command, kind, _ in every if kind == "git"]
    return any(inside and kind == "other" for _, kind, inside in every) \
        or any(command is not None and command.feeds_output for command, _, _ in every) \
        or not all(map(is_harmless, gits)) \
        or bool(gits) and any(
            GIT_RUNS_FROM.search(word) for command, kind, _ in every if command is not None
            for word in written_by(command, kind))


def shell_steps(text, depth=3, printed_runs=False):
    """The `cd` and git commands in a text, read as the shell reads it. None of them is
    certain. `printed_runs` is whether another program can run what the text prints."""
    commands, complete = readable_commands(text)
    steps = [] if complete else [("unread", NOT_READ)]
    kinds = [Line.kind_of(command) for command in commands]
    for position, (command, kind) in enumerate(zip(commands, kinds)):
        runs = printed_runs or feeds_a_program(commands, kinds, position)
        # A command that only prints or searches runs nothing, unless something could read
        # what it prints.
        if kind != "data" or runs or "other" in kinds:
            steps += steps_of(command, depth, runs)
        else:
            steps += steps_of_texts(code_of(command), depth, runs)
    return steps


def steps_of(command, depth=3, printed_runs=False):
    """The `cd` commands, and the git commands that `read_text` cannot read because a word is
    empty or has a space, such as `-C 'my repo'`. `read_text` finds the other git commands, so
    they are left out here."""
    words, steps, texts = command.words, [], [*command.data]
    # A shell runs the words that a `$(...)` in its words prints. To another program they are
    # only words.
    code = steps_of_texts(code_of(command), depth, Line.kind_of(command) == "data" and printed_runs
                          or starts_a_shell(words))
    if words and words[0].sure and words[0].text == "cd":
        return [*code, ("cd", words[1:])]
    spaced = [position for position, word in enumerate(words)
              if not word.text or re.search(r"\s", word.text)]
    # `find` can have several commands, and each one ends at `;` or `{} +`.
    found = any(word.text in EXEC for word in words)
    ends = [position for position, word in enumerate(words) if found and (
        word.text == ";" or word.text == "+" and words[position - 1].text == "{}")]
    seen = skipped = 0
    # A command that only sets variables runs nothing by itself. Its words are read with the
    # names, so `X=cd a; git ...` is a command, and the message in `X=git ...` is not.
    sets = words and (words[0].text in ("export", "declare", "local", "readonly", "typeset")
                      or all(ASSIGNMENT.match(word.text) for word in words))
    for position, word in enumerate(words):
        if position < skipped:
            continue
        if word.sure and re.search(r"(?:^|/)git$", word.text):
            seen += 1
            if seen > MOST_GITS:
                continue
            end = next((end for end in ends if end > position), len(words))
            git = Git(words[position + 1:end], sure=False, quoted=True)
            if any(position < place < end for place in spaced):
                steps.append(("git", git))
            if git.name in GIT_DATA:
                # The rest is a message, a pattern or a name.
                texts += programs_of(git)
                skipped = end
        elif re.search(r"\s", word.text) \
                and substitution_of(word.text) not in command.code:
            texts.append(word.text)
    if seen > MOST_GITS and can_lose(" ".join(word.text for word in words)):
        steps.append(("unread", NOT_READ))
    # The caller gives `read_text` the command as written, where `\\ngit` looks like one word,
    # so read the decoded texts too.
    code += [("text", list(read_text(decoded))) for decoded in command.decoded]
    return steps + code + steps_of_texts(texts, depth, printed_runs, named=not sets)


def steps_of_texts(texts, depth, printed_runs, named=True):
    """The steps of each text that a program gets, if there is a git command in it. `named` is
    whether what comes after a name such as `--exec=` is a text too."""
    steps = []
    for text in texts:
        if not depth:
            steps += [("unread", NOT_READ)] if needs_reading(text) else []
            continue
        known = []
        for reading in readings(text) if named else [re.sub(r"^[\w.-]+=!", "", text)]:
            found = shell_steps(reading, depth - 1, printed_runs)
            # Nothing says which reading is right, and one reading can have a command that loses
            # something while another does not, so keep each different one.
            if any(kind != "cd" for kind, _ in found) and shown(found) not in known:
                known.append(shown(found))
                steps.append(("text", found))
    return steps


def shown(steps):
    """The words of some steps, to compare them."""
    return [shown(step) if kind == "text" else step.shown if kind == "git" else
            [word.text for word in step] if kind == "cd" else step for kind, step in steps]


def starts_a_shell(words):
    """Whether one of SHELLS is where the name of a program goes: at the start, after a
    program such as `sudo` with its options, or after `-exec`."""
    texts = [word.text for word in words]
    if any(before in EXEC and text.split("/")[-1] in SHELLS
           for before, text in zip(texts, texts[1:])):
        return True
    # A shell with `-c` can come later, as in `flock f sh -c` and `"$SHELL" -c`.
    if any((name.split("/")[-1] in SHELLS or not word.sure) and re.fullmatch(r"-[a-z]*c", after)
           for name, word, after in zip(texts, words, texts[1:])):
        return True
    with_value, is_value = "", False
    for text in texts:
        name = text.split("/")[-1]
        if is_value:
            is_value = False
        elif name in SHELLS or text == ".":
            return True
        elif text.startswith("-"):
            is_value = len(text) == 2 and text[1] in with_value
        elif name in STARTERS:
            with_value = STARTERS[name]
        elif not ASSIGNMENT.match(text) and not re.fullmatch(r"[\d.]+[smhd]?", text):
            return False                # a program, and not the time of `timeout`
    return False


def substitution_of(text):
    """The code of a word that is only `$(...)`, also after the name of a variable, or None.
    `code` of the command has it too, unless quotes keep it for another program."""
    text = re.sub(r"^\w+\+?=", "", text)
    try:
        return text[2:-1] if text.startswith("$(") and closing(text, 2, ")") == len(text) else None
    except Unsure:
        return None


def readings(text):
    """What is left of a text without the name of an option, a setting or a variable at its
    start, as in `--exec=git ...`, `alias.x=!cd ...` and `-xgit ...`, and then the text."""
    if re.match(r"-*(?:message|msg|note|notes|title|body|description|subject|comment|reason|"
                r"summary|text|desc|details|label|caption|content)=",
                text, re.I):
        return [text]               # a message for a person
    named = re.match(r"(?:[\w.-]+\+?=)*!?", text).end()
    return [*([text[named:]] if named else []),
            *([text[2:]] if re.match(r"-[A-Za-z]\S", text) else []), text]


# The options of a command in GIT_DATA that start a program. git takes the start of a long name
# too, if no other option has it.
PROGRAMS = {"push": r"--(?:e|rece)[a-z-]*", "fetch": r"--upl[a-z-]*", "grep": r"--op[a-z-]*"}


def programs_of(git):
    """The texts with a space that a git command of GIT_DATA can run: the values of git's own
    options, and of the options in PROGRAMS."""
    found, name = [option.text for option in git.options], PROGRAMS.get(git.name)
    for word, following in zip(git.words, [*git.words[1:], None]) if name else ():
        value = re.match(name + "=(.*)", word.text, re.S)
        # In a group of letters such as `-nO`, a letter that takes a value ends the group, so
        # an `O` after such a letter is part of the value.
        pager = git.name == "grep" and re.match(r"-[^\WABCefm]*O(.+)", word.text, re.S)
        if value or pager:
            found.append((value or pager)[1])
        elif following and re.fullmatch(name, word.text):
            found.append(following.text)
    return [text for text in found if re.search(r"\s", text)]


def gits_in(steps):
    """The git commands of some steps, also those in a text."""
    for kind, step in steps:
        if kind == "git":
            yield step
        elif kind == "text":
            yield from gits_in(step)


class Line:
    """A whole command line, sorted: `steps` are the `cd` and git commands in their order, and
    `("text", steps)` for those of another program, whose `cd` changes no other folder.
    `odd` is why it is not certain what the line does, or "", `loose` is the text of
    everything that is no certain git command, and `texts` is what was read as the text of
    another program."""

    def __init__(self, text):
        self.steps, self.odd, self.loose, self.texts = [], "", "", []
        try:
            commands = read_commands(text)
        except Unsure as why:
            self.odd, self.loose = f"{why}", text
            self.read_shell(text)
            self.count = 2
            return
        self.count = len(commands)
        kinds = [self.kind_of(command) for command in commands]
        # `exit`, `return` and `:` run nothing. They count as running nothing only in a line
        # without git and without a substitution, because those can run a file or read the text.
        plain = not any(kind == "git" or command.code for command, kind in zip(commands, kinds))
        kinds = ["data" if plain and kind == "other" and command.words and command.words[0].sure
                 and command.words[0].text in ("exit", "return", ":") and not ASSIGNMENT.match(command.raw)
                 else kind for command, kind in zip(commands, kinds)]
        runs_data = "other" in kinds or can_run_written_text(commands, kinds)
        loose = []
        for position, (command, kind) in enumerate(zip(commands, kinds)):
            runs = feeds_a_program(commands, kinds, position)
            if kind == "other" or (kind == "data" and runs_data):
                text = "\n".join([command.raw, *command.data])
                loose.append(text)
                self.steps += steps_of(command, printed_runs=runs)
                self.read(text)
                loose += command.decoded
                self.texts += command.decoded
            elif kind == "cd":
                self.steps.append(("cd", command.words[1:]))
            elif kind == "git":
                self.add_git(command, loose)
            for code in command.code if kind != "other" else ():
                loose.append(code)
                # `read` comes last, because a `cd` that it finds counts for what follows.
                self.steps += steps_of_texts(command.parts.get(code, [code]), 4,
                                             runs and kind == "data")
                self.read(code)
            if not self.odd and not self.is_certain(command, kind):
                self.odd = (f"'{command.raw}' is outside the plain 'cd <path>' / 'git [-C "
                            "<path>] <subcommand> <args>' shapes the guard can follow")
        self.loose = "\n".join(loose)

    def read(self, text):
        self.texts.append(text)
        self.steps += read_text(text)

    def read_shell(self, text, printed_runs=False):
        """A text that a shell can get."""
        self.steps += steps_of_texts([text], 4, printed_runs)
        self.read(text)

    @staticmethod
    def kind_of(command):
        words = command.words
        if not words or not words[0].sure or ASSIGNMENT.match(command.raw):
            return "other"
        if words[0].text in ("cd", "set", "git"):
            return words[0].text
        return "data" if is_data(command) else "other"

    def add_git(self, command, loose):
        git = Git(command.words[1:])
        self.steps.append(("git", git))
        if not git.plain():
            loose.append(command.raw)
        # heredoc_data.py has taken out what is certain to be a message.
        for text in command.data:
            loose.append(text)
            self.read_shell(text)
        # The words of `commit` and the other GIT_DATA subcommands are messages and names, also
        # when git has options, so only what `programs_of` finds is read for them.
        programs = [word.text for word in command.words if re.search(r"\s", word.text)] \
            if git.name not in GIT_DATA else programs_of(git)
        for text in programs:
            loose.append(text)
            self.read_shell(text)
        for word in git.words if git.options and git.name in GIT_DATA else ():
            if re.search(r"\s", word.text):
                loose.append(word.text)
                self.read(word.text)

    @staticmethod
    def is_certain(command, kind):
        if command.redirected or command.code or not command.alone:
            return False
        if kind == "git":
            git = Git(command.words[1:])
            return git.plain() and (git.name in GIT_DATA or not any(
                re.search(r"\s", word.text) for word in git.words)
                or discard_of(git, None) is not None)
        if kind == "cd":
            return len(command.words) == 2 and command.words[1].sure
        return kind == "set" and all(
            re.fullmatch(r"[-+][a-zA-Z]+|[a-z]+", word.text) for word in command.words[1:])


SHELL_RM = re.compile(r"((?:^|[^\w-])(?:-exec|-execdir|-ok|-okdir|xargs|sudo|doas|command|exec|"
                      r"nohup|time|nice)|(?:^|[;&|(\n]))\s*rm(?=\s|$)")


def may_discard(text):
    """Whether a text has a word such as `reset` with its flag anywhere, as in git through a
    variable or an alias. The shell's own `rm` does not count. An `rm` is the shell's own when
    it is where the name of a program goes, or after a program that starts another one. The
    shell joins a line that ends with a backslash with the next one, so an `rm` at the start of
    that next line is not at the start of a command."""
    text = text.replace("\\\n", " ")
    if re.search(r"\breset\b", text) and re.search(r"--ha(?:rd?)?\b", text):
        return True
    if re.search(r"\bcheckout\s+(?:--\s+)?\.(?=\s|$)", text):
        return True
    text = SHELL_RM.sub(r"\1 shellrm", text)
    return bool(re.search(r"\b(?:checkout|switch|clean|rm|mv)\b", text)
                and re.search(FORCE + r"|--discard-changes\b", text, re.M))


# ---- following the commands ----------------------------------------------

class Walk:
    """Goes through the git commands in their order, and asks git what each would lose."""

    def __init__(self, folder, started):
        self.folder = folder    # None when it is not known
        self.started = started  # when the hook started, because reading takes time too
        self.lost = []          # (folder, the lines about it)
        self.unsure = ""        # why a command that discards could not be checked
        self.branch = ""        # why a branch that is moved could lose commits
        self.commits = ""       # which commits a reset would leave in no branch
        self.trees = {}         # what `forget` clears, per other working tree
        self.forget("")

    def forget(self, top):
        """Clear the record of what earlier commands did in the working tree `top`, which
        `git status` and HEAD do not show yet."""
        self.top = top          # the working tree that the rest is about
        self.stashes = []       # the stashes that came back into it
        self.on = ""            # the branch that is checked out by then, "" for none
        self.tip = ""           # the commit that it is at by then, "" when not known
        self.target = ""        # where a reset without --hard has moved the branch

    def git(self, folder, *args):
        """What git prints, or None when it fails. It runs no program that the repository
        names, and takes no lock."""
        left = TIME_LIMIT - (time.monotonic() - self.started)
        if left <= 0:
            raise Unsure(TOO_LONG)
        environment = {name: value for name, value in os.environ.items()
                       if name not in REPOSITORY_VARIABLES}
        try:
            done = subprocess.run(
                ["git", "-c", "core.fsmonitor=false", "-c", "core.quotePath=off", "-C",
                 folder, "--no-optional-locks", *args],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                env=environment, timeout=left)
        except subprocess.TimeoutExpired:
            raise Unsure(TOO_LONG) from None
        except OSError:
            return None
        except ValueError:          # a character that no name of a file can have
            raise Unsure("cannot read the name of a file or a folder") from None
        return None if done.returncode else done.stdout.decode(errors="replace")

    def commit(self, folder, name, kind="commit"):
        """The id of a commit or a tree, or None."""
        if not name or name.startswith("-"):
            return None
        return self.git(folder, "rev-parse", "-q", "--verify", f"{name}^{{{kind}}}")

    def go(self, steps):
        for kind, step in steps:
            if len(self.lost) >= SHOWN:
                return          # enough to deny it
            if kind == "cd":
                self.change_folder(step)
                continue
            if kind == "unread":
                self.unsure = step
                continue
            if kind == "text":
                folder = self.folder
                self.go(step)
                self.folder = folder
                continue
            try:
                self.look_at(step)
            except Unsure as why:
                self.unsure = str(why)
                if "in time" in self.unsure:
                    return

    def change_folder(self, words):
        self.folder = self.place(words[0] if len(words) == 1 else Word("", False)) \
            if words else os.path.expanduser("~")

    def place(self, word):
        """The folder that a word names, or None when it is not known."""
        if not word.sure or word.text in ("", "-"):
            return None
        if os.path.isabs(word.text):
            return word.text
        return self.folder and os.path.join(self.folder, word.text)

    def look_at(self, git):
        folder = self.place(git.folder) if git.folder else self.folder
        self.look_at_branch(git, folder)
        discard = discard_of(git, folder)
        if folder and git.name in ("reset", "checkout", "checkout-index", "switch", "stash"):
            self.start(folder)
            if discard and discard.lost == "tracked":
                self.look_at_commits(git, folder)
            self.follow(git, folder)
        if not discard:
            return
        if git.options:
            raise Unsure(f"'{git.shown}' passes git options before the subcommand that the "
                         "guard doesn't model")
        if not folder:
            raise Unsure(f"couldn't tell which repo '{git.shown}' runs in (a variable, "
                         "substitution or 'cd -' in the path; a variable is followed only "
                         "when the command assigns it a plain path at its start)")
        lines = self.what_goes(discard, folder)
        if lines:
            self.lost.append((folder, lines))

    def look_at_branch(self, git, folder):
        moved = moved_branch(git)
        if not moved or self.branch:
            return
        if not folder or not moved.sure or not git.plain():
            self.branch = f"the guard can't tell whether branch '{moved.text}' already exists"
        elif self.git(folder, "rev-parse", "--git-dir") is None:
            self.branch = f"the guard couldn't look up branch '{moved.text}' in {folder}"
        elif self.has_branch(folder, moved.text):
            self.branch = f"branch '{moved.text}' already exists"

    def has_branch(self, folder, name):
        return self.git(folder, "show-ref", "--verify", f"refs/heads/{name}") is not None

    def start(self, folder):
        """Turn to another working tree. What was done in the last one is still known when a
        later command comes back to it."""
        top = (self.git(folder, "rev-parse", "--show-toplevel") or "").rstrip("\n")
        if top == self.top:
            return
        self.trees[self.top] = self.stashes, self.on, self.tip, self.target
        if top in self.trees:
            self.top = top
            self.stashes, self.on, self.tip, self.target = self.trees[top]
        else:
            self.forget(top)
            self.tip = "HEAD"
            self.on = (self.git(folder, "symbolic-ref", "-q", "--short", "HEAD") or "").strip()

    def follow(self, git, folder):
        """Note what a command changes for the ones after it."""
        if git.name == "stash":
            action, rest = git.args[:1], git.args[1:]
            names = [arg for arg in rest if not arg.startswith("-")]
            if action == ["pop"] or (action == ["branch"] and names):
                name = "".join(names[:1] if action == ["pop"] else names[1:2]) or "0"
                self.stashes.append(f"stash@{{{name}}}" if name.isdigit() else name)
        elif git.name == "reset":
            if not discard_of(git, folder):
                self.target = one_operand(git)
        elif git.has("bBcC", "--orphan", "--create", "--force-create"):
            self.on = ""        # new branch: the old one keeps its commits
        else:
            name = one_operand(git)
            if name and self.has_branch(folder, name):
                self.on, self.tip, self.target = name, f"refs/heads/{name}", ""
            elif name == "-" or (name and self.commit(folder, name)):
                self.on = self.tip = self.target = ""

    def look_at_commits(self, git, folder):
        """Whether a reset leaves commits of the branch in no other branch, tag or remote
        branch. Then only the reflog has them. A target that does not exist makes the reset
        fail, so that reset loses no commits."""
        name, target = one_operand(git) if git.name == "reset" else "", self.target
        if name.startswith(("HEAD~", "HEAD^")):
            # Count from where the branch is when the reset runs, and not from where it is now.
            target = (self.target or self.tip) + name[len("HEAD"):]
        elif name not in ("", "HEAD", "@"):
            target = name
        commit = self.commit(folder, target)
        if not commit or not self.tip or self.commits:
            return
        others = [f"--exclude={self.on}"] if self.on else []
        count = self.git(folder, "rev-list", "--count", self.tip, "--not", commit.strip(),
                         *others, "--branches", "--tags", "--remotes")
        if count and count.strip() != "0":
            self.commits = (f"{count.strip()} commit(s) of {self.on or 'the detached HEAD'} "
                            "are in no other branch, tag or remote branch")

    def what_goes(self, discard, folder):
        """The lines of the status, and the files of a restored stash, that a command would
        overwrite or delete."""
        paths, source = discard.paths, discard.source
        if discard.lone and paths[0].sure and self.commit(folder, paths[0].text):
            return []           # a switch, which carries changes over or refuses
        if source and not (source.sure and self.commit(folder, source.text, "tree")):
            paths, source = [source, *(paths or [])] if paths is not None else None, None
        # Without a certain word for each path, the whole tree counts.
        scope = ["--", *(path.text for path in paths)] \
            if paths and all(path.sure for path in paths) else []
        lines = self.status(folder, {
            "tracked": ["-uno"], "untracked": ["-unormal"], "any": ["-uall", "--ignored"]}.get(
                discard.lost, ["-unormal", "--ignored"]), scope)
        if discard.side and not source and scope and self.in_conflict(folder):
            # Taking one side of a conflict loses nothing: the commits have both sides, and
            # `checkout -m` makes the conflict again.
            lines = [line for line in lines
                     if line[:2] not in ("DD", "AU", "UD", "UA", "DU", "AA", "UU")]
        marks = {"untracked": ("??",), "ignored": ("??", "!!"), "only ignored": ("!!",)}
        lines = [line for line in lines if line[:2] in marks.get(discard.lost, (line[:2],))]
        if source:
            lines += self.overwritten(folder, source.text, scope)
        return lines + ["from the stash that comes back first: " + name
                        for name in self.restored(discard, folder, scope)]

    def status(self, folder, options, scope):
        printed = self.git(folder, "status", "--porcelain", "-z", *options, *scope)
        if printed is None:
            raise Unsure(f"'git status' failed in {folder}, so the tree's state is unknown")
        lines, fields = [], iter(printed.split("\0"))
        for field in fields:
            if field:
                lines.append(field)
                if "R" in field[:2] or "C" in field[:2]:
                    next(fields, "")            # the old name
        return lines

    def in_conflict(self, folder):
        return any(self.commit(folder, head) for head in (
            "REBASE_HEAD", "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD"))

    def overwritten(self, folder, source, scope):
        """The untracked and ignored files that taking paths from a tree replaces."""
        there = self.git(folder, "ls-tree", "-r", "-z", "--name-only", "--full-tree", source)
        if there is None:
            raise Unsure(f"'git status' failed in {folder}, so the tree's state is unknown")
        names = set(there.split("\0"))
        return [line for line in self.status(
            folder, ["-uall", "--ignored=traditional"], scope)
            if line[:2] in ("??", "!!") and line[3:] in names]

    def restored(self, discard, folder, scope):
        """The files of the stashes that came back which a command would discard."""
        names = []
        for stash in self.stashes:
            if stash.startswith("-"):
                continue
            if discard.lost == "tracked":
                printed = self.git(folder, "diff", "--name-only", "-z", f"{stash}^1", stash,
                                   *(scope or ["--"]))
            else:
                printed = self.git(folder, "ls-tree", "-r", "-z", "--name-only", f"{stash}^3")
            names += filter(None, (printed or "").split("\0"))
        return names


# ---- the answer -----------------------------------------------------------

def deny_dirty(lost):
    """The answer for a command that would discard something."""
    listing, count = [], 0
    for folder, lines in lost:
        count += len(lines)
        listing += [f"in {folder}:", *(f"  {printable(line)}" for line in lines)]
    more = f"\n  ... ({count} dirty paths in all)" if count > SHOWN else ""
    shown = "\n".join(listing[:SHOWN + 1])
    return answer(
        "deny",
        f"⛔ DESTRUCTIVE GIT COMMAND DENIED: dirty tree ({count} path(s)); the agent was told "
        "to ask you first.",
        "This git command would discard uncommitted work -- the working tree is dirty "
        f"({count} path(s), from git status --porcelain):\n{shown}{more}\n"
        "Denied rather than asked: an ask is a silent no-op under auto permission mode. Do "
        "not retry around this. Ask the user whether these changes can be lost -- they may "
        "be another session's work in a shared checkout -- or commit/stash them first.")


def printable(line):
    """`line` with `?` for each character that is not printable, so that the name of a file
    cannot start a new line or control the terminal."""
    return "".join(sign if sign.isprintable() else "?" for sign in line)


def answer(decision, message, reason):
    # The systemMessage reaches the person, and additionalContext the agent.
    return {"systemMessage": message, "hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": decision,
        "permissionDecisionReason": reason, "additionalContext": reason}}


def inherited():
    """Why the status is not about the repository that git will use, or ""."""
    names = [name for name in REPOSITORY_VARIABLES if os.environ.get(name)]
    return (f"runs with {', '.join(names)} set in its environment, so git acts on the repo "
            "that names rather than the one checked") if names else ""


def reasons_to_ask(line, walk):
    """([why the person has to be asked], whether it is a routine step). The list has every
    reason, because the person sees only what the guard says."""
    reasons, routine = [], False
    if walk.unsure:
        reasons.append(
            "This git command discards uncommitted work if the tree is dirty, and the guard "
            f"{walk.unsure}. Run 'git status --short' in that repo first; if anything is "
            "listed that isn't yours to drop, stop and ask the user.")
    if walk.branch:
        reasons.append(
            "This resets a branch pointer ('checkout -B' / 'switch -C' / 'branch -f' / "
            f"'branch -M|-C' / 'worktree add -B' / 'update-ref') and {walk.branch}. Commits only on its "
            "current tip stop being reachable from any branch. Confirm they are safe to "
            "drop, or create a new branch instead.")
    if walk.commits:
        reasons.append(
            f"This moves a branch back, and {walk.commits}. Only the reflog has them "
            "afterwards. Confirm that they can go, or make a branch or a tag there first.")
    gits = list(gits_in(line.steps))
    for fits, patterns, reason in ASKS:
        git = next((git for git in gits if fits(git)), None)
        if git or (line.loose and all(re.search(pattern, line.loose, re.M)
                                     for pattern in patterns)):
            # For a git command in a text, it is not certain that this is all that runs.
            routine = not reasons and line.count == 1 and bool(git) and all(
                is_routine(other) and not other.quoted for other in gits if fits(other))
            reasons.append(reason)
    return reasons, routine and len(reasons) == 1


def is_routine(git):
    """Whether a command is one of two steps that skills run as cleanup: deleting a remote
    branch that is not a trunk, and removing a worktree."""
    if not git:
        return False
    if deletes_on_remote(git):
        return not any(re.split("[:/]", arg)[-1] in TRUNKS for arg in git.args)
    return git.name == "worktree"


def asks_hold(payload):
    """Whether the program that runs the hook waits for the person when a hook asks. ZCode
    does not. It adds fields of its own, in camelCase, to the input. An environment variable of
    ZCode would not show this, because Claude Code that was started from a ZCode terminal
    inherits it."""
    given = os.environ.get("GUARD_ASK_ENFORCED", "")
    if given in ("0", "1"):
        return given == "1"
    return "hookEventName" not in payload and "transcriptPath" not in payload


def resolved(command):
    """The command without the text of a commit message in a heredoc, and with the variables
    that it assigns at its start. Both modules leave unchanged what they are not sure of."""
    if "<<" in command:
        from heredoc_data import strip
        command = strip(command)
    if "$" in command and re.search(r"(?:^|[\s;&])[a-z_][a-z0-9_]*=", command):
        from shell_vars import resolve
        command = resolve(command)
    return command


def decide(payload):
    """The answer of the hook, or None."""
    given = payload.get("tool_input")
    command = given.get("command") if isinstance(given, dict) else None
    # Read on only for `git`, or for a word such as `reset` that git through a variable has.
    if not isinstance(command, str) or not re.search(
            r"git|reset|checkout|switch|clean|\brm\b|\bmv\b|push|branch|stash|restore|"
            r"worktree|reflog|filter-repo|update-ref|read-tree|\bgc\b", command):
        return None
    started = time.monotonic()
    Reader.until = started + READ_LIMIT
    line = Line(resolved(command))
    gits = list(gits_in(line.steps))
    # `read_text` cannot say where a word ends, so the git commands that it finds do not count
    # here.
    known = [git for git in gits if git.sure or git.quoted]
    unnamed = [*filter(unnamed_repository, [*known, *urls_in_text("\n".join(line.texts))])]
    # What is only in a text, such as that of `bash -c`, is not certain to be a command.
    certain = any(git.sure for git in unnamed) or not asks_hold(payload)
    message = f"⚠️  git remote set-url WITHOUT A PATH: {UNNAMED}"
    if unnamed and certain:
        return answer("deny", message, UNNAMED)
    folder = payload.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    walk = Walk(folder, started)
    walk.go(line.steps)
    if walk.lost:
        return deny_dirty(walk.lost)
    discards = any(discard_of(git, None) for git in gits) \
        or may_discard(line.loose)
    if discards:
        walk.unsure = walk.unsure or line.odd or inherited()
    elif walk.unsure not in (TOO_LONG, NOT_READ):
        walk.unsure = ""
    moved = next(filter(None, map(moved_branch, gits)), None)
    if moved and not walk.branch and (line.odd or inherited()):
        walk.branch = f"the guard can't tell whether branch '{moved.text}' already exists"
    reasons, routine = reasons_to_ask(line, walk)
    if unnamed and not reasons:
        return answer("ask", message, UNNAMED)
    if not reasons:
        return None
    reason = "\n\nAlso: ".join([*reasons, *([UNNAMED] if unnamed else [])])
    decision = "ask"
    if not asks_hold(payload) and not routine:
        decision = "deny"
        reason += ("\n\nDenied rather than asked: this harness does not enforce an ask, so a "
                   "deny is the only pause that holds. Do not retry around this. Stop and "
                   "report; if the command is really intended, the user can run it by hand.")
    return answer(decision, f"⚠️  DESTRUCTIVE GIT COMMAND: {reason}", reason)


class OutOfTime(Exception):
    """The guard has to answer now, because the hook is about to be stopped."""


def stop_reading(*_):
    raise OutOfTime(TOO_LONG)


def stop_the_clock():
    """Turn the alarm off, so that it cannot lose an answer that is ready."""
    if hasattr(signal, "SIGALRM"):
        signal.alarm(0)


def main():
    if hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, stop_reading)
        signal.alarm(ANSWER_LIMIT)
    payload = json.loads(sys.stdin.buffer.read().decode(errors="replace"))
    try:
        found = decide(payload) if isinstance(payload, dict) else None
        stop_the_clock()
    except Exception as error:  # An error here must not look like a clean check.
        stop_the_clock()
        reason = (f"git-guard stopped with an error ({type(error).__name__}: {error}), so this "
                  "command was NOT checked for destructive git actions. Confirm what it does.")
        waits = not isinstance(payload, dict) or asks_hold(payload)
        found = answer("ask" if waits else "deny", f"⚠️  {reason}", reason)
    if found:
        sys.stdout.buffer.write((json.dumps(found, ensure_ascii=False) + "\n").encode(
            errors="replace"))


if __name__ == "__main__":
    main()
