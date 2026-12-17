"""Tests for preserving worktrees when aborting an AMASE task."""

import glob
import os
import shutil
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ABORT_TASK = os.path.join(REPO_ROOT, "scripts", "abort-task.sh")


class TestAbortTaskPreservesWorktree(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="amase-abort-task-test-")
        self.repo_dir = os.path.join(self.tmpdir, "repo")
        self.worktree = os.path.join(self.repo_dir, ".worktrees", "TASK-211")
        os.makedirs(self.repo_dir)
        subprocess.run(["git", "init", "-b", "main"], cwd=self.repo_dir, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.repo_dir, check=True)

        with open(os.path.join(self.repo_dir, ".gitignore"), "w", encoding="utf-8") as f:
            f.write(".worktrees/\n*.log\n")
        with open(os.path.join(self.repo_dir, "tracked.py"), "w", encoding="utf-8") as f:
            f.write("original = True\n")
        subprocess.run(["git", "add", ".gitignore", "tracked.py"], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=self.repo_dir, check=True, capture_output=True)
        subprocess.run(
            ["git", "worktree", "add", "-b", "feature/TASK-211", self.worktree],
            cwd=self.repo_dir,
            check=True,
            capture_output=True,
        )

        with open(os.path.join(self.worktree, "tracked.py"), "w", encoding="utf-8") as f:
            f.write("original = False\n")
        with open(os.path.join(self.worktree, "new_source.py"), "w", encoding="utf-8") as f:
            f.write("new_source = 'keep me'\n")
        with open(os.path.join(self.worktree, ".amase-worker.log"), "w", encoding="utf-8") as f:
            f.write("worker output to retain\n")

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_abort_archives_dirty_worktree_and_renames_branch(self):
        result = subprocess.run(
            [ABORT_TASK, "--repo", self.repo_dir, "--task", "TASK-211", "--cancel"],
            cwd=self.repo_dir,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(os.path.exists(self.worktree))
        self.assertTrue(os.path.isfile(os.path.join(self.repo_dir, ".amase", "failures", "TASK-211.cancelled")))
        archives = glob.glob(os.path.join(self.repo_dir, ".amase", "recovered-worktrees", "TASK-211-*"))
        self.assertEqual(len(archives), 1)
        archive = archives[0]
        self.assertTrue(os.path.isfile(os.path.join(archive, "tracked.py")))
        self.assertTrue(os.path.isfile(os.path.join(archive, "new_source.py")))
        with open(os.path.join(archive, "tracked.py"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "original = False\n")
        with open(os.path.join(archive, "new_source.py"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "new_source = 'keep me'\n")
        with open(os.path.join(archive, ".amase-worker.log"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "worker output to retain\n")

        branch = subprocess.run(
            ["git", "-C", archive, "branch", "--show-current"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        self.assertTrue(branch.startswith("recovered/TASK-211/"), branch)
        self.assertEqual(
            subprocess.run(
                ["git", "-C", self.repo_dir, "branch", "--list", "feature/TASK-211"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip(),
            "",
        )


if __name__ == "__main__":
    unittest.main()
