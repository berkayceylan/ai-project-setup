"""Exercise worker isolation through the worktree command-line interface."""

import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from cli_support import run_cli, symlink_or_skip


SCRIPT = Path(__file__).resolve().parents[1] / "ai-project-setup" / "scripts" / "worktrees.py"


@unittest.skipUnless(shutil.which("git"), "Git is required for worktree tests")
class WorktreesTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name).resolve()
        self.root = self.workspace / "primary project"
        self.root.mkdir()
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        global_config = self.workspace / "empty-gitconfig"
        global_config.touch()
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(global_config))
        self.git(self.root, "init", "--initial-branch=main")
        for key, value in (
            ("user.name", "Worktree Test"),
            ("user.email", "worktree@example.invalid"),
            ("commit.gpgsign", "false"),
            ("core.autocrlf", "false"),
        ):
            self.git(self.root, "config", "--local", key, value)
        (self.root / "shared.txt").write_text("base\n", encoding="utf-8")
        self.git(self.root, "add", "shared.txt")
        self.git(self.root, "commit", "-m", "Initial commit")
        self.base = self.git(self.root, "rev-parse", "HEAD")

    def git(self, root, *args):
        return run_cli(
            ["git", "-C", str(root), *args],
            env=self.env, text=True, capture_output=True, check=True,
        ).stdout.strip()

    def run_worktrees(self, *tasks, write=False):
        command = [sys.executable, str(SCRIPT), str(self.root)]
        for task in tasks:
            command.extend(("--task", task))
        if write:
            command.append("--write")
        return run_cli(
            command, env=self.env, cwd=self.workspace, text=True, capture_output=True,
        )

    def worker(self, slug):
        return self.workspace / f"{self.root.name}-agent-{slug}"

    def state(self):
        return (
            self.git(self.root, "show-ref"),
            self.git(self.root, "worktree", "list", "--porcelain"),
            self.git(self.root, "status", "--porcelain"),
            sorted(self.workspace.iterdir()),
        )

    def assert_refused(self, *tasks):
        before = self.state()
        result = self.run_worktrees(*tasks, write=True)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.state(), before)

    def test_project_local_helpers_do_not_dirty_a_clean_repository(self):
        skill = self.root / ".agents/skills/ai-project-setup"
        shutil.copytree(SCRIPT.parents[1], skill, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
        self.git(self.root, "add", ".agents")
        self.git(self.root, "commit", "-m", "Install project skill")
        env = self.env.copy()
        env.pop("PYTHONDONTWRITEBYTECODE", None)
        env.pop("PYTHONPYCACHEPREFIX", None)
        for script in (skill / "scripts").glob("*.py"):
            result = run_cli([sys.executable, str(script), "--help"], cwd=self.root, env=env,
                             capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, (script, result.stderr))
        result = run_cli([sys.executable, str(skill / "scripts/worktrees.py"), str(self.root),
                          "--task", "review", "--write"], cwd=self.root, env=env,
                         capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.worker("review").is_dir())
        self.assertFalse(any(skill.rglob("__pycache__")))
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")

    def test_preview_leaves_repository_and_sibling_paths_unchanged(self):
        before = self.state()
        result = self.run_worktrees("docs", "tests")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.state(), before)

    def test_workers_share_base_and_integrate_disjoint_commits_in_primary(self):
        result = self.run_worktrees("docs", "tests", write=True)
        self.assertEqual(result.returncode, 0, result.stderr)

        for slug in ("docs", "tests"):
            worker = self.worker(slug)
            self.assertEqual(self.git(worker, "rev-parse", "HEAD"), self.base)
            self.assertEqual(self.git(worker, "branch", "--show-current"), f"agent/{slug}")
            self.assertEqual(self.git(worker, "status", "--porcelain"), "")
            (worker / f"{slug}.txt").write_text(f"{slug}\n", encoding="utf-8")
            self.git(worker, "add", f"{slug}.txt")
            self.git(worker, "commit", "-m", f"Add {slug}")

        self.assertFalse((self.worker("docs") / "tests.txt").exists())
        self.assertFalse((self.worker("tests") / "docs.txt").exists())
        self.assertEqual(self.git(self.root, "rev-parse", "HEAD"), self.base)
        self.assertEqual(self.git(self.root, "branch", "--show-current"), "main")
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")

        for slug in ("docs", "tests"):
            self.git(self.root, "cherry-pick", f"agent/{slug}")
            self.assertEqual((self.root / f"{slug}.txt").read_text(encoding="utf-8"), f"{slug}\n")
        self.assertEqual(self.git(self.root, "status", "--porcelain"), "")

    def test_refuses_untracked_and_tracked_changes(self):
        untracked = self.root / "untracked.txt"
        untracked.write_text("owner's file\n", encoding="utf-8")
        self.assert_refused("docs")
        self.assertEqual(untracked.read_text(encoding="utf-8"), "owner's file\n")
        untracked.unlink()

        tracked = self.root / "shared.txt"
        tracked.write_text("owner's changes\n", encoding="utf-8")
        self.assert_refused("docs")
        self.assertEqual(tracked.read_text(encoding="utf-8"), "owner's changes\n")

    def test_refuses_duplicate_and_unsafe_slugs_before_creating_any_worker(self):
        for slug in ("docs", "../escape", "a/b", "two words"):
            with self.subTest(slug=slug):
                self.assert_refused("docs", slug)

    def test_branch_collision_preflights_every_worker(self):
        self.git(self.root, "branch", "agent/tests")

        self.assert_refused("docs", "tests")

    def test_case_insensitive_repository_rejects_case_collision(self):
        self.git(self.root, "config", "core.ignoreCase", "true")
        self.git(self.root, "branch", "Agent/TESTS")
        self.assert_refused("docs", "tests")

    def test_path_collision_preflights_every_worker(self):
        existing = self.worker("tests")
        existing.mkdir()
        owned = existing / "keep.txt"
        owned.write_text("keep\n", encoding="utf-8")

        self.assert_refused("docs", "tests")
        self.assertEqual(owned.read_text(encoding="utf-8"), "keep\n")

    def test_dangling_symlink_preflights_every_worker(self):
        existing = self.worker("tests")
        target = self.workspace / "missing"
        symlink_or_skip(existing, target, target_is_directory=True)
        link_target = existing.readlink()

        self.assert_refused("docs", "tests")
        self.assertEqual(existing.readlink(), link_target)
        self.assertFalse(target.exists())
