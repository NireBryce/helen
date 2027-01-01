#!/usr/bin/env python3
"""Runs helen's tests, one process for each test file, as CI does. This is how to run them:

  python3 scripts/tests.py                      every file in tests/
  python3 scripts/tests.py test_helen test_ship only these files
  python3 scripts/tests.py -j 4                 at most 4 processes, instead of one per core

A file can be named as `test_helen`, `tests.test_helen` or `tests/test_helen.py`.

`python3 -m unittest discover -t . -s tests` runs the same tests one file after the other, and
takes several times as long.

For each file that fails, it prints what unittest printed. The last lines give the number of
tests and name the files that failed. It needs Python 3.11 and nothing outside the standard
library.

Exit status: 0 when every file passed, 1 when one failed, 2 when an argument names no test file.
"""
import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


def test_files(repo, names):
    """The test files of `repo` as module names: all of them, or those that `names` has."""
    found = sorted(f"tests.{path.stem}" for path in (repo / "tests").glob("test_*.py"))
    if not names:
        return found
    wanted = ["tests." + Path(name.removesuffix(".py")).name.removeprefix("tests.")
              for name in names]
    unknown = [name for name, module in zip(names, wanted) if module not in found]
    if unknown:
        raise LookupError(f"no such test file: {', '.join(unknown)}")
    return list(dict.fromkeys(wanted))


def run(repo, module):
    """(the module, the exit status, what unittest printed, the seconds it took)."""
    started = time.monotonic()
    done = subprocess.run([sys.executable, "-m", "unittest", module], cwd=repo,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT)
    return (module, done.returncode, done.stdout.decode(errors="replace"),
            time.monotonic() - started)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*", help="test files to run (default: all)")
    parser.add_argument("-j", "--jobs", type=int, default=os.cpu_count() or 1,
                        help="processes at a time (default: one for each core)")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1],
                        help="the checkout to test (default: the one of this script)")
    args = parser.parse_args()
    try:
        modules = test_files(args.repo, args.files)
    except LookupError as error:
        parser.error(str(error))
    if not modules:
        parser.error(f"no test files in {args.repo / 'tests'}")

    started, count, failed = time.monotonic(), 0, []
    with ThreadPoolExecutor(max(1, args.jobs)) as pool:
        for future in as_completed([pool.submit(run, args.repo, module) for module in modules]):
            module, status, output, seconds = future.result()
            ran = re.findall(r"^Ran (\d+) tests? in ", output, re.M)
            count += int(ran[-1]) if ran else 0
            if status:
                failed.append(module)
                print(f"\n==== {module} failed (exit {status}) ====\n{output}", flush=True)
            else:
                print(f"ok  {module}  {seconds:.0f}s", flush=True)
    print(f"\nRan {count} tests in {len(modules)} file(s) in {time.monotonic() - started:.0f}s")
    if failed:
        print(f"FAILED: {' '.join(sorted(failed))}")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
