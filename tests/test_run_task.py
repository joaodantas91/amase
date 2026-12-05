"""Unit tests for scripts/run-task.sh retry feedback and auto-split wiring."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN_TASK = os.path.join(REPO_ROOT, "scripts", "run-task.sh")


class TestRunTaskRetryAndSplit(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="amase-run-task-test-")
        self.repo_dir = os.path.join(self.tmpdir, "repo")
        self.home_dir = os.path.join(self.tmpdir, "home")
        os.makedirs(self.repo_dir)
        os.makedirs(self.home_dir)
        subprocess.run(["git", "init", "-b", "main"], cwd=self.repo_dir, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.repo_dir, check=True)
        with open(os.path.join(self.repo_dir, "README.md"), "w", encoding="utf-8") as f:
            f.write("test\n")
        subprocess.run(["git", "add", "README.md"], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=self.repo_dir, check=True, capture_output=True)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _env(self):
        env = os.environ.copy()
        env["HOME"] = self.home_dir
        return env

    def test_is_executable_and_valid_bash(self):
        self.assertTrue(os.access(RUN_TASK, os.X_OK))
        res = subprocess.run(["bash", "-n", RUN_TASK], capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_retry_failure_output_injected_into_rules_and_feedback_file(self):
        res = subprocess.run(
            [
                RUN_TASK,
                "--repo",
                self.repo_dir,
                "--task",
                "TASK-99",
                "--failure-output",
                "AssertionError: expected 200 got 500",
            ],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        wt = os.path.join(self.repo_dir, ".worktrees", "TASK-99")
        feedback_file = os.path.join(wt, ".amase-retry-feedback.txt")
        rules_file = os.path.join(wt, ".amase-rules.md")
        self.assertTrue(os.path.isfile(feedback_file))
        self.assertTrue(os.path.isfile(rules_file))

        with open(feedback_file, "r", encoding="utf-8") as f:
            self.assertIn("AssertionError: expected 200 got 500", f.read())
        with open(rules_file, "r", encoding="utf-8") as f:
            rules = f.read()
        self.assertIn("PREVIOUS ATTEMPT FAILURE FEEDBACK", rules)
        self.assertIn("AssertionError: expected 200 got 500", rules)

    def test_stale_worktree_failure_log_persisted_across_retry(self):
        # First run creates worktree
        first = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-98"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)

        wt = os.path.join(self.repo_dir, ".worktrees", "TASK-98")
        with open(os.path.join(wt, ".amase-worker.log"), "w", encoding="utf-8") as f:
            f.write("line1\nTypeError: boom in handler\n")
        with open(os.path.join(wt, ".amase-failed"), "w", encoding="utf-8") as f:
            f.write("")

        # Second run should capture stale failure log before pruning and inject it
        second = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-98"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        temp_fail_dir = os.path.join(self.repo_dir, ".amase", "failures")
        self.assertTrue(os.path.isfile(os.path.join(temp_fail_dir, "TASK-98.log")))
        self.assertTrue(os.path.isfile(os.path.join(temp_fail_dir, "TASK-98.count")))
        repo_fail_dir = os.path.join(REPO_ROOT, ".amase", "failures")
        self.assertFalse(os.path.exists(os.path.join(repo_fail_dir, "TASK-98.log")))
        self.assertFalse(os.path.exists(os.path.join(repo_fail_dir, "TASK-98.count")))
        with open(os.path.join(wt, ".amase-rules.md"), "r", encoding="utf-8") as f:
            self.assertIn("TypeError: boom in handler", f.read())

    def test_repeated_failure_in_retrospectives_invokes_pm_split(self):
        retro_dir = os.path.join(self.home_dir, ".amase")
        os.makedirs(retro_dir, exist_ok=True)
        retro_path = os.path.join(retro_dir, "retrospectives.jsonl")
        with open(retro_path, "w", encoding="utf-8") as f:
            for idx in range(2):
                f.write(
                    json.dumps(
                        {
                            "project": os.path.abspath(self.repo_dir),
                            "task_id": "TASK-97",
                            "failure_signature": "COMPILER_ERROR",
                            "reason": f"Build failed attempt {idx + 1}",
                        }
                    )
                    + "\n"
                )

        res = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-97"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("Auto-splitting via scripts/pm.py --split", res.stdout)
        with open(os.path.join(self.repo_dir, ".worktrees", "TASK-97", ".amase-rules.md"), "r", encoding="utf-8") as f:
            self.assertIn("Build failed attempt 2", f.read())

    def test_persisted_failure_reason_file_surfaced_on_retry(self):
        fail_dir = os.path.join(self.repo_dir, ".amase", "failures")
        os.makedirs(fail_dir, exist_ok=True)
        with open(os.path.join(fail_dir, "TASK-96.reason"), "w", encoding="utf-8") as f:
            f.write("Test gate failed in worktree: AssertionError: expected 1 got 2\n")
        with open(os.path.join(fail_dir, "TASK-96.log"), "w", encoding="utf-8") as f:
            f.write("Traceback...\nAssertionError: expected 1 got 2\n")

        res = subprocess.run(
            [
                RUN_TASK,
                "--repo",
                self.repo_dir,
                "--task",
                "TASK-96",
                "--failure-output",
                os.path.join(fail_dir, "TASK-96.log"),
                "--retry-count",
                "1",
            ],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        wt = os.path.join(self.repo_dir, ".worktrees", "TASK-96")
        with open(os.path.join(wt, ".amase-retry-feedback.txt"), "r", encoding="utf-8") as f:
            feedback = f.read()
        self.assertIn("Failure reason: Test gate failed in worktree: AssertionError: expected 1 got 2", feedback)
        with open(os.path.join(wt, ".amase-rules.md"), "r", encoding="utf-8") as f:
            rules = f.read()
        self.assertIn("Test gate failed in worktree: AssertionError: expected 1 got 2", rules)


if __name__ == "__main__":
    unittest.main()
