"""use-a-worktree's worktree.py, in throwaway repositories with a bare `origin` and a
stand-in for `gh` that knows no pull request unless a test adds one.

The tests of `prune` cover what it removes, and what it has to keep: a worktree with
changes, with commits that did not land, pushed without a commit, too new, on a protected
branch, outside the root, and the one that it runs in."""

import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WT = (ROOT / '.agents/skills/use-a-worktree'
      / 'scripts/worktree.py')

# Answers the REST path for a branch's pull requests from $FAKE_PRS
# ({branch: [pr, ...]}), and refuses `gh pr`, as a cloud session does.
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from urllib.parse import parse_qs
args = sys.argv[1:]
prs = json.loads(os.environ.get("FAKE_PRS", "{}"))
path, _, query = args[-1].partition("?")
if args[0] == "api" and path == "repos/{owner}/{repo}/pulls" and prs != "refuse":
    asked = parse_qs(query)
    owner, _, branch = asked["head"][0].partition(":")
    if owner == "{owner}" and asked["state"] != ["open"]:
        print(json.dumps(prs.get(branch, [])))
        sys.exit(0)
sys.exit("HTTP 403: GraphQL is not available")
'''


CONFIG = '''[use-a-worktree]
base = "origin/experimental"
protected = ["release"]
'''


def git_env(**extra):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith('GIT_')}
    env.update(GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.invalid',
               GIT_COMMITTER_NAME='t',
               GIT_COMMITTER_EMAIL='t@example.invalid',
               GIT_CONFIG_GLOBAL=os.environ["GIT_CONFIG_GLOBAL"], GIT_CONFIG_NOSYSTEM='1', **extra)
    return env


ENV = git_env()


def git(cwd, *args):
    return subprocess.run(['git', '-C', str(cwd), *args], check=True,
                          capture_output=True, text=True,
                          env=ENV).stdout.strip()


def commit(cwd, name, text='x\n'):
    (Path(cwd) / name).write_text(text)
    git(cwd, 'add', name)
    git(cwd, 'commit', '-qm', f'add {name}')


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.t = Path(os.path.realpath(self.tmp.name))
        bin_ = self.t / 'bin'
        bin_.mkdir()
        (bin_ / 'gh').write_text(FAKE_GH)
        (bin_ / 'gh').chmod(0o755)
        self.env = git_env(PATH=f"{bin_}:{os.environ['PATH']}")
        self.env.pop('AGENT_SCRATCH', None)
        self.origin = self.t / 'origin.git'
        git(self.t, 'init', '-q', '--bare', '-b', 'experimental', str(self.origin))
        self.repo = self.t / 'repo'
        git(self.t, 'init', '-q', '-b', 'experimental', str(self.repo))
        (self.repo / '.helen').mkdir()
        (self.repo / '.helen/config.toml').write_text(CONFIG)
        (self.repo / '.gitignore').write_text('.claude/worktrees/\n')
        git(self.repo, 'add', '.')
        commit(self.repo, 'base')
        git(self.repo, 'remote', 'add', 'origin', str(self.origin))
        git(self.repo, 'push', '-qu', 'origin', 'experimental')
        self.root = self.t / 'scratch'

    def run_(self, *args, cwd=None, env=None):
        return subprocess.run([str(WT), *args], cwd=cwd or self.repo,
                              env=env or self.env, text=True,
                              capture_output=True)

    def new(self, branch, *more):
        result = self.run_('new', branch, '--root', str(self.root), *more)
        self.assertEqual(result.returncode, 0, result.stderr)
        return Path(result.stdout.strip())

    def worktrees(self):
        return [line[9:] for line in git(self.repo, 'worktree', 'list',
                                         '--porcelain').splitlines()
                if line.startswith('worktree ')]

    def branches(self):
        return git(self.repo, 'branch', '--format=%(refname:short)').split()


class NewTest(Base):
    def test_creates_and_prints_only_the_path(self):
        result = self.run_('new', 'feat/a-b', '--root', str(self.root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, f"{self.root / 'wt-a-b'}\n")
        path = self.root / 'wt-a-b'
        self.assertEqual(git(path, 'branch', '--show-current'), 'feat/a-b')
        self.assertEqual(git(path, 'rev-parse', 'HEAD'),
                         git(self.repo, 'rev-parse', 'origin/experimental'))

    def test_env_root_and_base(self):
        commit(self.repo, 'local-only')  # local experimental ahead of origin
        env = dict(self.env, AGENT_SCRATCH=str(self.root))
        result = self.run_('new', 'plain', 'experimental', env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        path = self.root / 'wt-plain'
        self.assertEqual(result.stdout.strip(), str(path))
        self.assertEqual(git(path, 'rev-parse', 'HEAD'),
                         git(self.repo, 'rev-parse', 'experimental'))

    def test_default_root_is_the_main_checkouts_claude_worktrees(self):
        # the same directory whether run from the main checkout or a
        # linked worktree
        expected = self.repo / '.claude' / 'worktrees'
        result = self.run_('new', 'feat/one')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(expected / 'wt-one'))
        result = self.run_('new', 'feat/two', cwd=expected / 'wt-one')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(expected / 'wt-two'))

    def test_refuses_existing_branch_path_or_remote(self):
        self.new('feat/a')
        result = self.run_('new', 'feat/a', '--root', str(self.root))
        self.assertEqual(result.returncode, 1)
        self.assertIn('refs/heads/feat/a already exists', result.stderr)
        result = self.run_('new', 'fix/a', '--root', str(self.root))  # same dir
        self.assertEqual(result.returncode, 1)
        self.assertIn('wt-a already exists', result.stderr)
        self.assertNotIn('fix/a', self.branches())
        git(self.repo, 'push', '-q', 'origin', 'experimental:refs/heads/feat/r')
        result = self.run_('new', 'feat/r', '--root', str(self.root))
        self.assertEqual(result.returncode, 1)
        self.assertIn('refs/remotes/origin/feat/r already exists',
                      result.stderr)

    def test_refuses_unusable_name(self):
        result = self.run_('new', 'feat/a b', '--root', str(self.root))
        self.assertEqual(result.returncode, 1)
        self.assertIn('not a usable branch name', result.stderr)


class PruneTest(Base):
    def setUp(self):
        super().setUp()
        # landed: one commit, cherry-picked onto origin's experimental (new SHA)
        self.landed = self.new('feat/landed')
        commit(self.landed, 'l')
        git(self.landed, 'push', '-q', 'origin', 'HEAD:refs/heads/feat/landed')
        git(self.repo, 'cherry-pick', '-x',
            git(self.landed, 'rev-parse', 'HEAD'))
        git(self.repo, 'push', '-q', 'origin', 'experimental')
        git(self.repo, 'push', '-q', 'origin', '--delete', 'feat/landed')
        # unlanded, pushed
        self.open_ = self.new('feat/open')
        commit(self.open_, 'o')
        git(self.open_, 'push', '-q', 'origin', 'HEAD:refs/heads/feat/open')
        # landed but dirty
        self.dirty = self.new('feat/dirty')
        (self.dirty / 'base').write_text('changed\n')
        # fresh: nothing ahead, never pushed
        self.fresh = self.new('feat/fresh')
        # pushed, nothing ahead
        self.pushed = self.new('feat/pushed')
        git(self.pushed, 'push', '-q', 'origin', 'HEAD:refs/heads/feat/pushed')
        # detached at experimental: what a landing script can leave
        self.detached = self.root / 'wt-detached'
        git(self.repo, 'worktree', 'add', '-q', '--detach',
            str(self.detached), 'origin/experimental')
        # under the root but not made by `new` (a harness's own worktree):
        # never touched, even though it's fresh
        self.foreign = self.root / 'agent-1234'
        git(self.repo, 'worktree', 'add', '-q', str(self.foreign), '-b',
            'worktree-agent-1234', 'origin/experimental')
        # outside the root: never touched, even though it's fresh
        self.outside = self.t / 'elsewhere'
        git(self.repo, 'worktree', 'add', '-q', str(self.outside), '-b',
            'feat/outside', 'origin/experimental')

    def prune(self, *more, env=None):
        return self.run_('prune', '--root', str(self.root), '--min-age', '0',
                         *more, env=env)

    def line(self, out, path):
        return next(line for line in out.splitlines()
                    if f'  {path}  ' in line)

    def test_dry_run_reports_and_removes_nothing(self):
        before = self.worktrees()
        result = self.prune()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.worktrees(), before)
        out = result.stdout
        self.assertTrue(self.line(out, self.landed).startswith('remove'))
        self.assertIn('1 ahead, landed; not on origin',
                      self.line(out, self.landed))
        self.assertIn('NOT landed; on origin', self.line(out, self.open_))
        self.assertTrue(self.line(out, self.dirty).startswith('keep'))
        self.assertIn('dirty', self.line(out, self.dirty))
        self.assertTrue(self.line(out, self.fresh).startswith('remove'))
        self.assertIn('pushed, nothing ahead', self.line(out, self.pushed))
        self.assertTrue(self.line(out, self.detached).startswith('remove'))
        self.assertNotIn(str(self.outside), out)
        self.assertNotIn(str(self.foreign), out)
        self.assertNotIn(f'  {self.repo}  ', out)
        self.assertIn('3 removable; nothing done', out)

    def test_yes_removes_exactly_the_safe_ones(self):
        result = self.prune('--yes')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        left = set(self.worktrees())
        for path in (self.landed, self.fresh, self.detached):
            self.assertNotIn(str(path), left)
            self.assertFalse(path.exists())
        for path in (self.open_, self.dirty, self.pushed, self.outside,
                     self.foreign, self.repo):
            self.assertIn(str(path), left)
        names = self.branches()
        self.assertNotIn('feat/landed', names)
        self.assertNotIn('feat/fresh', names)
        for kept in ('feat/open', 'feat/dirty', 'feat/pushed', 'feat/outside'):
            self.assertIn(kept, names)
        self.assertEqual((self.dirty / 'base').read_text(), 'changed\n')

    def age(self, path, minutes):
        """Backdates the worktree's HEAD and index, which prune ages by."""
        gitdir = Path(git(path, 'rev-parse', '--absolute-git-dir'))
        when = time.time() - minutes * 60
        for name in ('HEAD', 'index'):
            if (gitdir / name).exists():
                os.utime(gitdir / name, (when, when))

    def merged(self, branch, oid):
        return dict(self.env, FAKE_PRS=json.dumps(
            {branch: [{'number': 3, 'state': 'closed', 'merged_at': 'then',
                       'head': {'sha': oid}}]}))

    def test_it_names_the_ignored_files_that_go_too(self):
        (self.repo / ".git/info/exclude").write_text(".env\nbuild/\n")
        path = self.new("feat/ignored")
        (path / ".env").write_text("x\n")
        (path / "build").mkdir()
        (path / "build/out").write_text("x\n")
        said = self.run_("prune", "--root", str(self.root), "--min-age", "0").stdout
        self.assertIn("not on origin; its ignored files go too: .env, build/\n", said)
        for number in range(9):
            (path / f"{number}.env").write_text("x\n")
        (self.repo / ".git/info/exclude").write_text("*.env\nbuild/\n")
        said = self.run_("prune", "--root", str(self.root), "--min-age", "0").stdout
        self.assertRegex(said, r"go too: .*, and 6 more\n")

    def test_merged_pr_counts_as_landed(self):
        # pushed, nothing ahead, and gh records a merged PR whose head is
        # this tip: a merge-commit landing, which patch-id can't see
        self.age(self.pushed, 120)
        env = self.merged('feat/pushed', git(self.pushed, 'rev-parse', 'HEAD'))
        result = self.prune(env=env)
        line = self.line(result.stdout, self.pushed)
        self.assertIn('landed (PR merged)', line)
        self.assertTrue(line.startswith('remove'), line)

    def test_a_pr_closed_without_a_merge_is_not_landed(self):
        self.age(self.pushed, 120)
        tip = git(self.pushed, 'rev-parse', 'HEAD')
        env = dict(self.env, FAKE_PRS=json.dumps({'feat/pushed': [
            {'number': 3, 'state': 'closed', 'merged_at': None,
             'head': {'sha': tip}}]}))
        line = self.line(self.prune(env=env).stdout, self.pushed)
        self.assertTrue(line.startswith('keep'), line)

    def test_a_failed_lookup_keeps_the_worktree_and_says_so(self):
        self.age(self.pushed, 120)
        env = dict(self.env, FAKE_PRS='"refuse"')
        line = self.line(self.prune(env=env).stdout, self.pushed)
        self.assertTrue(line.startswith('keep'), line)
        self.assertIn('gh could not say whether its PR merged', line)
        line = self.line(self.prune().stdout, self.pushed)
        self.assertNotIn('could not say', line)

    def test_without_gh_the_lookup_has_failed(self):
        self.age(self.pushed, 120)
        only_git = self.t / 'only-git'
        only_git.mkdir()
        for name in ('git', 'python3'):
            (only_git / name).symlink_to(shutil.which(name))
        result = self.prune(env=dict(self.env, PATH=str(only_git)))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('gh could not say whether its PR merged',
                      self.line(result.stdout, self.pushed))

    def test_files_that_are_not_utf_8(self):
        # Two files that differ only in a byte that is not UTF-8. One landed.
        for name, content in (('one', b'caf\xe9\n'), ('two', b'caf\xe8\n')):
            path = self.new(f'feat/{name}')
            (path / 'latin').write_bytes(content)
            git(path, 'add', 'latin')
            git(path, 'commit', '-qm', name)
        landed, kept = self.root / 'wt-one', self.root / 'wt-two'
        git(landed, 'push', '-q', 'origin', 'HEAD:experimental')
        result = self.prune()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('NOT landed', self.line(result.stdout, kept))

    def test_a_branch_name_is_quoted_in_the_lookup(self):
        path = self.root / 'wt-odd'
        git(self.repo, 'worktree', 'add', '-q', str(path), '-b', 'feat/a&b#c',
            'origin/experimental')
        git(path, 'push', '-q', 'origin', 'feat/a&b#c')
        self.age(path, 120)
        env = self.merged('feat/a&b#c', git(path, 'rev-parse', 'HEAD'))
        line = self.line(self.prune(env=env).stdout, path)
        self.assertIn('landed (PR merged)', line)

    def test_merged_pr_of_an_old_same_named_branch_is_not_landed(self):
        # pushed, nothing ahead; the only merged PR from that name had
        # another head (an ancestor of this tip, as experimental's history is)
        self.age(self.pushed, 120)
        env = self.merged('feat/pushed', git(self.repo, 'rev-parse',
                                             'origin/experimental~1'))
        line = self.line(self.prune(env=env).stdout, self.pushed)
        self.assertTrue(line.startswith('keep'), line)
        self.assertIn('pushed, nothing ahead', line)

    def test_merged_pr_does_not_bypass_min_age(self):
        # a brand-new branch reusing a merged PR's name, even one whose head
        # is this very tip, is kept until it is --min-age old
        tip = git(self.fresh, 'rev-parse', 'HEAD')
        env = self.merged('feat/fresh', tip)
        result = self.run_('prune', '--root', str(self.root), '--yes',
                           env=env)
        line = self.line(result.stdout, self.fresh)
        self.assertTrue(line.startswith('keep'), line)
        self.assertIn('touched 0m ago', line)
        self.assertTrue(self.fresh.exists())
        self.assertIn('feat/fresh', self.branches())

    def test_never_removes_a_protected_branch(self):
        # a clean worktree on a protected branch that otherwise reads
        # as fresh or landed must keep its worktree AND its branch
        git(self.repo, 'switch', '-q', '--detach')  # frees experimental
        for name in ('experimental', 'main', 'master', 'release'):
            path = self.root / f'wt-prot-{name}'
            if name == 'experimental':
                git(self.repo, 'worktree', 'add', '-q', str(path),
                    'experimental')
            else:
                git(self.repo, 'worktree', 'add', '-q', str(path), '-b', name,
                    'origin/experimental')
            env = self.merged(name, git(path, 'rev-parse', 'HEAD'))
            self.age(path, 120)
            result = self.prune('--yes', env=env)
            line = self.line(result.stdout, path)
            self.assertTrue(line.startswith('keep'), result.stdout)
            self.assertIn('protected', line)
            self.assertTrue(path.exists())
            self.assertIn(name, self.branches())

    def test_min_age_protects_a_new_worktree(self):
        result = self.run_('prune', '--root', str(self.root), '--yes')
        self.assertIn('touched 0m ago', self.line(result.stdout, self.fresh))
        self.assertTrue(self.fresh.exists())
        self.assertIn('touched 0m ago', self.line(result.stdout, self.detached))
        self.assertTrue(self.detached.exists())
        self.assertFalse(self.landed.exists())

    def test_never_removes_the_worktree_it_runs_in(self):
        result = self.run_('prune', '--root', str(self.root), '--min-age',
                           '0', '--yes', cwd=self.fresh)
        self.assertIn('the worktree this runs in', result.stdout)
        self.assertTrue(self.fresh.exists())


class Scratch(Base):
    """scratch, reset and drop: a throwaway detached worktree, restored and
    removed only when `scratch` marked it."""

    def scratch(self, *more):
        result = self.run_("scratch", "experimental", "--root",
                           str(self.root), *more)
        self.assertEqual(result.returncode, 0, result.stderr)
        return Path(result.stdout.strip())

    def test_creates_a_detached_marked_worktree(self):
        path = self.scratch()
        self.assertEqual(path, self.root / "scratch-experimental")
        self.assertEqual(git(path, "rev-parse", "HEAD"),
                         git(self.repo, "rev-parse", "experimental"))
        self.assertEqual(git(path, "branch", "--show-current"), "")
        admin = Path(git(path, "rev-parse", "--absolute-git-dir"))
        marker = json.loads((admin / "agent-scratch.json").read_text())
        self.assertEqual(marker["path"], str(path))
        self.assertEqual(git(path, "status", "--porcelain"), "")

    def test_repo_and_name(self):
        other = self.t / "other"
        subprocess.run(["git", "init", "-q", "-b", "main", str(other)],
                       check=True)
        commit(other, "elsewhere")
        result = self.run_("--repo", str(other), "scratch", "main", "--name",
                           "probe", "--root", str(self.root))
        self.assertEqual(result.returncode, 0, result.stderr)
        path = Path(result.stdout.strip())
        self.assertEqual(path, self.root / "scratch-probe")
        self.assertTrue((path / "elsewhere").exists())

    def test_a_name_is_one_directory_under_the_root(self):
        for name, expected in (("scratch-../../x", "scratch-..-..-x"),
                               ("scratch-probe", "scratch-probe"),
                               ("a/b", "scratch-a-b")):
            result = self.run_("scratch", "experimental", "--name", name,
                               "--root", str(self.root))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(Path(result.stdout.strip()), self.root / expected,
                             name)

    def test_refuses_an_existing_path_and_an_unknown_ref(self):
        self.scratch()
        again = self.run_("scratch", "experimental", "--root", str(self.root))
        self.assertNotEqual(again.returncode, 0)
        self.assertIn("already exists", again.stderr)
        unknown = self.run_("scratch", "no-such-ref", "--root", str(self.root))
        self.assertNotEqual(unknown.returncode, 0)
        self.assertIn("names no commit", unknown.stderr)

    def test_reset_drops_edits_untracked_files_and_commits(self):
        path = self.scratch()
        start = git(path, "rev-parse", "HEAD")
        (path / "base").write_text("edited\n")
        commit(path, "planted")
        (path / "base").write_text("edited again\n")
        (path / "untracked.txt").write_text("x\n")
        git(path, "init", "-q", "nested")
        (path / "nested/file").write_text("x\n")
        result = self.run_("reset", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((path / "nested").exists())
        self.assertEqual(git(path, "rev-parse", "HEAD"), start)
        self.assertEqual(git(path, "status", "--porcelain", "--ignored"), "")

    def test_drop_removes_it(self):
        path = self.scratch()
        (path / "untracked.txt").write_text("x\n")
        result = self.run_("drop", str(path))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(path.exists())
        self.assertNotIn(str(path), self.worktrees())

    def test_refuses_a_worktree_scratch_did_not_make(self):
        made_by_new = self.new("feat/kept")
        (made_by_new / "work.txt").write_text("keep me\n")
        for command in ("reset", "drop"):
            for target in (made_by_new, self.repo):
                result = self.run_(command, str(target))
                self.assertNotEqual(result.returncode, 0, (command, target))
                self.assertIn("refusing", result.stderr)
        self.assertTrue((made_by_new / "work.txt").exists())
        self.assertIn(str(made_by_new), self.worktrees())

    def test_refuses_a_marker_naming_another_path(self):
        path = self.scratch()
        admin = Path(git(path, "rev-parse", "--absolute-git-dir"))
        (admin / "agent-scratch.json").write_text(json.dumps(
            {"commit": git(path, "rev-parse", "HEAD"), "ref": "x",
             "path": str(self.repo)}))
        (path / "untracked.txt").write_text("x\n")
        result = self.run_("reset", str(path))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("names another path", result.stderr)
        self.assertTrue((path / "untracked.txt").exists())

    def test_drop_refuses_the_worktree_it_runs_in(self):
        path = self.scratch()
        result = self.run_("drop", str(path), cwd=path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("runs in", result.stderr)
        self.assertTrue(path.exists())


class SettingsTest(Base):
    def test_repo_acts_on_another_repository(self):
        result = self.run_('--repo', str(self.repo), 'new', 'feat/far',
                           '--root', 'relative', cwd=self.t)
        self.assertEqual(result.returncode, 0, result.stderr)
        # a relative --root is the caller's, not the target repository's
        self.assertEqual(result.stdout.strip(),
                         str(self.t / 'relative' / 'wt-far'))

    def test_inherited_git_dir_does_not_redirect_it(self):
        other = self.t / 'other'
        git(self.t, 'init', '-q', str(other))
        env = dict(self.env, GIT_DIR=str(other / '.git'))
        result = self.run_('new', 'feat/hook', '--root', str(self.root),
                           env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('feat/hook', self.branches())

    def test_base_falls_back_to_origin_head_then_refuses(self):
        (self.repo / '.helen/config.toml').unlink()
        # From 2.48, `git fetch` creates a missing origin/HEAD by itself.
        git(self.repo, 'config', 'remote.origin.followRemoteHEAD', 'never')
        result = self.run_('new', 'feat/x', '--root', str(self.root))
        self.assertEqual(result.returncode, 1)
        self.assertIn('no base branch', result.stderr)
        git(self.repo, 'remote', 'set-head', 'origin', 'experimental')
        path = self.new('feat/x')
        self.assertEqual(git(path, 'rev-parse', 'HEAD'),
                         git(self.repo, 'rev-parse', 'origin/experimental'))

    def test_refuses_an_unignored_root_inside_the_repository(self):
        (self.repo / '.gitignore').write_text('')
        result = self.run_('new', 'feat/x')
        self.assertEqual(result.returncode, 1)
        self.assertIn('does not ignore it', result.stderr)
        self.assertNotIn('feat/x', self.branches())

    def test_reads_the_config_under_agents_and_refuses_two(self):
        other = self.repo / '.agents/.helen'
        other.mkdir(parents=True)
        (other / 'config.toml').write_text(CONFIG)
        result = self.run_('new', 'feat/x', '--root', str(self.root))
        self.assertEqual(result.returncode, 1)
        self.assertIn('keep one', result.stderr)
        (self.repo / '.helen/config.toml').unlink()
        self.new('feat/x')

    def test_refuses_an_unknown_key(self):
        (self.repo / '.helen/config.toml').write_text(
            '[use-a-worktree]\nbse = "origin/experimental"\n')
        result = self.run_('new', 'feat/x', '--root', str(self.root))
        self.assertEqual(result.returncode, 1)
        self.assertIn('takes only base, root, protected', result.stderr)


if __name__ == '__main__':
    unittest.main()
