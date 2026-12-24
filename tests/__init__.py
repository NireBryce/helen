"""Clear the variables a git hook exports, so a test's `git -C <tmp>` acts on
the temporary repository and never on the one the hook runs in."""
import os

for name in list(os.environ):
    if name.startswith("GIT_"):
        del os.environ[name]
