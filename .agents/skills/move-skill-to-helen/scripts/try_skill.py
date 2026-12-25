#!/usr/bin/env python3
"""Have an agent follow a skill on a throwaway repository, and show what it did.

  try_skill.py --skill NAME [--repo DIR] [--bin DIR] [--timeout SECONDS]
               [--log FILE] [--resume SESSION] [--agents] <prompt>

It starts `claude -p` in this helen checkout, which runs a model on the user's
account, and prints each tool call, the answer, and whether the agent loaded the
skill. The agent can run any command and edit any file, so:
  - --repo has to be in the system's temporary directory, and outside helen. It
    cannot be a worktree of a repository that is somewhere else;
  - each remote of --repo has to be a directory in the temporary directory, or a
    made-up address: one that has `example` as its host or as its GitHub owner. A
    push then reaches nothing that is kept. For a clone of a repository of the
    user, remove the remote first.

It gives the agent's git an identity of its own, so that a test commit does not
use or sign with the user's. --bin puts a directory first on PATH, for a stand-in
such as a `gh` that answers from a file. --resume sends another message to an
earlier trial, such as the answer to a question, by the session it printed.
--agents lets the agent start subagents, for a skill that has them as a step. Each
one uses the account too, and needs time, so raise --timeout (default: 300 seconds).
--log keeps the whole transcript (default: a new file, which it names).

Write the prompt as a user would, and do not name the skill: a skill that is not
found from an ordinary request does not work.

Exit status: 0 when the agent answered and had loaded the skill; 1 when it did
not; 2 on usage or a refusal. Python 3.11+, standard library only.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HELEN = Path(__file__).resolve().parents[4]
TOOLS = ["Bash", "Read", "Edit", "Write", "Skill"]
AGENT_TOOL = "Agent"
SHOWN = 400
MADE_UP = re.compile(r"^(?:\w+://)?(?:[^@/]+@)?(?:"
                     r"(?:[\w-]+\.)*example(?:\.\w+)?(?::\d+)?[:/]"
                     r"|github\.com[:/]example/)")


def problems(repo):
    """Why an agent must not be let loose on this directory."""
    found = []
    temporary = Path(tempfile.gettempdir()).resolve()
    if not repo.is_dir():
        return [f"{repo} is not a directory"]
    if not repo.is_relative_to(temporary) or repo == temporary:
        found.append(f"{repo} is not inside {temporary}")
    if repo.is_relative_to(HELEN) or HELEN.is_relative_to(repo):
        found.append(f"{repo} and this helen checkout overlap")
    common = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--path-format=absolute",
         "--git-common-dir"], capture_output=True, text=True)
    store = Path(common.stdout.rstrip("\n")).resolve()
    if common.returncode == 0 and not store.is_relative_to(temporary):
        found.append(f"its commits go to {store}, which is not in {temporary}")
    remotes = subprocess.run(
        ["git", "-C", str(repo), "config", "--get-regexp",
         r"^remote\..*\.(url|pushurl)$"], capture_output=True, text=True)
    for line in remotes.stdout.splitlines():
        url = line.split(" ", 1)[1]
        place = (repo / url).resolve()
        if not MADE_UP.match(url) and not (
                place.is_dir() and place.is_relative_to(temporary)):
            found.append(f"its remote {url} can be real")
    return found


def loads(name, call, skill):
    """Whether a tool call is the agent loading the skill."""
    if name == "Skill":
        return call.get("skill", "").split(":")[-1] == skill
    return f"skills/{skill}/SKILL.md" in json.dumps(call)


def show(transcript, skill):
    """Print the tool calls and the answer: (answered, loaded, session)."""
    answered, loaded, session = False, False, ""
    for line in transcript.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        session = event.get("session_id") or session
        if event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block["type"] == "tool_use":
                    loaded = loaded or loads(block["name"], block["input"],
                                             skill)
                    print(f"TOOL {block['name']} "
                          f"{json.dumps(block['input'])[:SHOWN]}")
        elif event.get("type") == "result":
            answered = bool(event.get("result")) and not event.get("is_error")
            print(f"\nANSWER\n{event.get('result')}\n")
    return answered, loaded, session


def main(argv=None):
    parser = argparse.ArgumentParser(prog="try_skill.py",
                                     description=__doc__.split("\n")[0])
    parser.add_argument("--skill", required=True)
    parser.add_argument("--repo", default=".", help="the throwaway repository")
    parser.add_argument("--bin", help="a directory to put first on PATH")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("--log", help="where to keep the transcript")
    parser.add_argument("--resume", metavar="SESSION")
    parser.add_argument("--agents", action="store_true",
                        help="let the agent start subagents")
    parser.add_argument("prompt")
    args = parser.parse_args(argv)
    if not (HELEN / ".agents/skills" / args.skill / "SKILL.md").is_file():
        parser.error(f"helen has no skill {args.skill}")
    repo = Path(args.repo).resolve()
    found = problems(repo)
    if found:
        parser.error("; ".join(found))
    environment = dict(os.environ)
    if args.bin:
        environment["PATH"] = (f"{Path(args.bin).resolve()}{os.pathsep}"
                               + environment.get("PATH", ""))
    command = ["claude", "-p", args.prompt, "--add-dir", str(repo),
               "--allowedTools", *TOOLS,
               *([AGENT_TOOL] if args.agents else []),
               "--output-format", "stream-json", "--verbose"]
    if args.resume:
        command += ["--resume", args.resume]
    with tempfile.TemporaryDirectory() as folder:
        identity = Path(folder) / "gitconfig"
        identity.write_text("[user]\n\tname = trial\n\temail = trial@example."
                            "invalid\n[init]\n\tdefaultBranch = main\n")
        environment.update(GIT_CONFIG_GLOBAL=str(identity),
                           GIT_CONFIG_NOSYSTEM="1")
        timed_out = False
        try:
            result = subprocess.run(command, cwd=HELEN, env=environment,
                                    capture_output=True, text=True,
                                    stdin=subprocess.DEVNULL,
                                    timeout=args.timeout)
            transcript, errors = result.stdout, result.stderr
        except FileNotFoundError:
            parser.error("claude is not installed")
        except subprocess.TimeoutExpired as error:
            timed_out = True
            transcript = (error.stdout or b"").decode(errors="replace")
            errors = ""
    if args.log:
        log = Path(args.log)
        log.write_text(transcript)
    else:
        handle, name = tempfile.mkstemp(prefix="try-skill-", suffix=".jsonl")
        with os.fdopen(handle, "w") as stream:
            stream.write(transcript)
        log = Path(name)
    answered, loaded, session = show(transcript, args.skill)
    if timed_out:
        print(f"stopped after {args.timeout:g} seconds")
    if not answered and errors.strip():
        print(errors.strip()[-1000:])
    print(f"skill {args.skill}: {'loaded' if loaded else 'NOT LOADED'}")
    print(f"session: {session or 'none'}\ntranscript: {log}")
    # An earlier message can have loaded it.
    return 0 if answered and (loaded or args.resume) else 1


if __name__ == "__main__":
    sys.exit(main())
