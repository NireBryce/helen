"""Clear the variables a git hook exports, so a test's `git -C <tmp>` acts on
the temporary repository and never on the one the hook runs in. Then keep git
from reading the config of the person who runs the tests: it can sign each
commit, which asks that person for an approval. Git reads tests/gitconfig instead.

A test that gives git an environment of its own keeps GIT_CONFIG_GLOBAL from this one."""
import os

for name in list(os.environ):
    if name.startswith("GIT_"):
        del os.environ[name]
# A file and not variables: git clears those for the repository that receives a local push.
os.environ["GIT_CONFIG_GLOBAL"] = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                               "gitconfig")
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
