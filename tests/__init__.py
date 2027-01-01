"""Clear the variables a git hook exports, so a test's `git -C <tmp>` acts on
the temporary repository and never on the one the hook runs in. Then keep git
from reading the config of the person who runs the tests: it can sign each
commit, which asks that person for an approval.

Last, turn off the maintenance that git starts by itself after a commit. It can still be at
work in a temporary repository when a test removes it, and the removal then fails. A test
that sets GIT_CONFIG_COUNT itself does not get these settings."""
import os

for name in list(os.environ):
    if name.startswith("GIT_"):
        del os.environ[name]
os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
# In variables and not in a file, because many tests set GIT_CONFIG_GLOBAL again.
SETTINGS = {"maintenance.auto": "false", "gc.auto": "0"}
os.environ["GIT_CONFIG_COUNT"] = str(len(SETTINGS))
for number, (key, value) in enumerate(SETTINGS.items()):
    os.environ[f"GIT_CONFIG_KEY_{number}"] = key
    os.environ[f"GIT_CONFIG_VALUE_{number}"] = value
