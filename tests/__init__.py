"""Clear the variables a git hook exports, so a test's `git -C <tmp>` acts on
the temporary repository and never on the one the hook runs in. Then keep git
from reading the config of the person who runs the tests: it can sign each
commit, which asks that person for an approval."""
import os

for name in list(os.environ):
    if name.startswith("GIT_"):
        del os.environ[name]
os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
