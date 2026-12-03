"""Unit tests for settle-task.sh script."""

import os
import subprocess
import unittest

SETTLE_TASK = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "scripts",
    "settle-task.sh",
)


class TestSettleTaskExecutable(unittest.TestCase):
    def test_is_executable(self):
        self.assertTrue(os.access(SETTLE_TASK, os.X_OK))


class TestSettleTaskInvocation(unittest.TestCase):
    def test_no_args_shows_usage_or_errors_gracefully(self):
        res = subprocess.run(
            ["bash", SETTLE_TASK],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(res.returncode, 0)

    def test_task_id_only(self):
        res = subprocess.run(
            ["bash", SETTLE_TASK, "--task", "TASK-02"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(res.returncode, 0)

    def test_with_repo_flag(self):
        res = subprocess.run(
            ["bash", SETTLE_TASK, "--repo", "/tmp", "--task", "TASK-02"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(res.returncode, 0)


class TestSettleTaskShebang:
    def test_bash_shebang(self):
        with open(SETTLE_TASK, "r", encoding="utf-8") as f:
            first_line = f.readline().strip()
        self.assertEqual(first_line, "#!/usr/bin/env bash")


if __name__ == "__main__":
    unittest.main()
