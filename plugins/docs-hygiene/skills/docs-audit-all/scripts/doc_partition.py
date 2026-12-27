#!/usr/bin/env python3
"""Split the docs into groups of about the same length, one for each agent.

  doc_partition.py [--agents N] [--repo DIR]

Each doc lands in one group. `X.md` stays with `X-for-agents.md` and `X-history.md`, and
a page that is a link stays with the page it points at. Docs about one area stay
together while the groups stay even: a folder in the wiki or the docs is an area, and
so are the skills. It prints the words and the files of each group.

--agents is the number of groups (default: 5). --repo is any directory in the checkout
(default: the current one). docscope.py, beside it, says which docs there are and which
settings change that.

Exit status: 0; 1 when a doc is in no group or in two, or on a refusal; 2 on usage.
Python 3.11+, standard library only.
"""
import argparse
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True      # a copy of a skill holds no other files
import docscope  # noqa: E402

SUFFIXES = ("-for-agents", "-history")
DOC_FOLDERS = ("wiki", "docs", "doc")


def words(root, rel):
    doc_path = Path(root) / rel
    return 0 if doc_path.is_symlink() else len(doc_path.read_text(errors="replace").split())


def units(root, docs):
    """[{files}]: the files that have to stay together, which are a page with its short
    version and its history, and a link with the page that it points at."""
    root = Path(root)
    parent = {doc_name: doc_name for doc_name in docs}

    def find(doc):
        while parent[doc] != doc:
            parent[doc] = parent[parent[doc]]
            doc = parent[doc]
        return doc

    def union(first, second):
        if first in parent and second in parent:
            parent[find(first)] = find(second)

    for doc_name in docs:
        doc_path = root / doc_name
        if doc_path.is_symlink():
            # From the top, without the `..` of a link to another folder.
            union(doc_name, os.path.normpath(Path(doc_name).parent / doc_path.readlink()))
        stem = doc_name[:-3] if doc_name.endswith(".md") else doc_name
        for suffix in SUFFIXES:
            if stem.endswith(suffix):
                union(doc_name, stem[:-len(suffix)] + ".md")
    groups = {}
    for doc_name in docs:
        groups.setdefault(find(doc_name), []).append(doc_name)
    return [dict(files=sorted(unit_files)) for unit_files in groups.values()]


def rule_area(root, rel, areas):
    text = (Path(root) / rel).read_text(errors="replace")
    match = re.match(r"---\n(.*?)\n---", text, re.S)
    globs = re.findall(r'^\s*-\s*"?([^"\n]+)"?', match.group(1), re.M) if match else []
    for name in areas:
        if any(name in glob for glob in globs):
            return name
    return "rule:" + Path(rel).stem


def area(root, rel, areas):
    parts = rel.split("/")
    if parts[0] in DOC_FOLDERS:
        return parts[1] if len(parts) > 2 else parts[0]
    if rel.startswith(".agents/rules/"):
        return rule_area(root, rel, areas)
    if rel.startswith((".agents/skills/", ".helen/", ".agents/.helen/")):
        return "skills"
    return "core"


def partition(root, group_count):
    docs, areas = docscope.docs(root), docscope.read_settings(root)["areas"]
    all_units = units(root, docs)
    for unit in all_units:
        unit["words"] = sum(words(root, file_name) for file_name in unit["files"])
        unit["area"] = area(root, unit["files"][0], areas)
    target = sum(unit["words"] for unit in all_units) / group_count
    groups = [dict(words=0, files=[], areas=set()) for _ in range(group_count)]
    for unit in sorted(all_units, key=lambda unit: (-unit["words"], unit["files"][0])):
        same = [group for group in groups if unit["area"] in group["areas"]
                and group["words"] + unit["words"] <= target * 1.15]
        group = min(same or groups, key=lambda group: group["words"])
        group["words"] += unit["words"]
        group["files"] += unit["files"]
        group["areas"].add(unit["area"])
    return docs, all_units, groups


def verify(docs, groups, all_units=None):
    """List of problems; empty means every doc is in exactly one group."""
    seen, problems = {}, []
    for group_index, group in enumerate(groups):
        for file_name in group["files"]:
            if file_name in seen:
                problems.append(f"{file_name}: assigned twice (groups {seen[file_name]} "
                                f"and {group_index})")
            seen[file_name] = group_index
    problems += [f"{doc}: unassigned" for doc in docs if doc not in seen]
    problems += [f"{file_name}: not an in-scope doc"
                 for file_name in seen if file_name not in docs]
    for unit in all_units or []:
        if len({seen.get(file_name) for file_name in unit["files"]}) > 1:
            problems.append(f"unit split across groups: {unit['files']}")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(prog="doc_partition.py",
                                 description=__doc__.split("\n")[0])
    parser.add_argument("--agents", type=int, default=5)
    parser.add_argument("--repo", default=".", help="a directory in the checkout")
    args = parser.parse_args(argv)
    if args.agents < 1:
        parser.error("--agents takes a number above 0")
    docs, all_units, groups = partition(docscope.top_of(args.repo), args.agents)
    for group_number, group in enumerate(groups, 1):
        print(f"group {group_number}: {group['words']} words, {len(group['files'])} files "
              f"(areas: {', '.join(sorted(group['areas'])) or '-'})")
        for file_name in sorted(group["files"]):
            print(f"  {file_name}")
    problems = verify(docs, groups, all_units)
    for problem in problems:
        print(f"SELF-CHECK FAILED: {problem}", file=sys.stderr)
    print(f"\n{len(docs)} docs, {sum(group['words'] for group in groups)} words, "
          f"{args.agents} groups; self-check {'FAILED' if problems else 'ok'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
