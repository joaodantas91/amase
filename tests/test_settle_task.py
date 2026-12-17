"""Unit tests for settle-task.sh script."""

import os
import shutil
import subprocess
import tempfile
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
        with tempfile.TemporaryDirectory() as tmpdir:
            res = subprocess.run(
                ["bash", SETTLE_TASK, "--task", "TASK-02"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertFalse(os.path.exists(os.path.join(tmpdir, ".amase", "failures")))

    def test_with_repo_flag(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            res = subprocess.run(
                ["bash", SETTLE_TASK, "--repo", tmpdir, "--task", "TASK-02"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertFalse(os.path.exists(os.path.join(tmpdir, ".amase", "failures")))


class TestSettleTaskShebang(unittest.TestCase):
    def test_bash_shebang(self):
        with open(SETTLE_TASK, "r", encoding="utf-8") as f:
            first_line = f.readline().strip()
        self.assertEqual(first_line, "#!/usr/bin/env bash")

    def test_records_unreleased_changelog_on_merge(self):
        with open(SETTLE_TASK, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("release.py record-unreleased", content)
        merge_idx = content.index('Merged $BRANCH_NAME into main.')
        record_idx = content.index("release.py record-unreleased")
        self.assertGreater(record_idx, merge_idx)
        self.assertIn("CHANGELOG.md", content[record_idx:])


class TestSettleTaskFailureReasons(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="amase-settle-test-")
        self.repo_dir = os.path.join(self.tmpdir, "repo")
        self.home_dir = os.path.join(self.tmpdir, "home")
        os.makedirs(self.repo_dir)
        os.makedirs(self.home_dir)
        subprocess.run(["git", "init", "-b", "main"], cwd=self.repo_dir, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.repo_dir, check=True)
        os.makedirs(os.path.join(self.repo_dir, ".amase"), exist_ok=True)
        with open(os.path.join(self.repo_dir, "README.md"), "w", encoding="utf-8") as f:
            f.write("init\n")
        gate_path = os.path.join(self.repo_dir, ".amase", "test-gate.sh")
        with open(gate_path, "w", encoding="utf-8") as f:
            f.write("#!/usr/bin/env bash\nexit 0\n")
        os.chmod(gate_path, 0o755)
        subprocess.run(["git", "add", "."], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=self.repo_dir, check=True, capture_output=True)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _create_worktree(self, task_id):
        wt = os.path.join(self.repo_dir, ".worktrees", task_id)
        os.makedirs(os.path.dirname(wt), exist_ok=True)
        subprocess.run(
            ["git", "worktree", "add", "-b", f"feature/{task_id}", wt],
            cwd=self.repo_dir,
            check=True,
            capture_output=True,
        )
        return wt

    def _run_settle(self, task_id):
        env = os.environ.copy()
        env["HOME"] = self.home_dir
        return subprocess.run(
            ["bash", SETTLE_TASK, "--repo", self.repo_dir, "--task", task_id],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_test_gate_failure_persists_concrete_reason_and_log(self):
        wt = self._create_worktree("TASK-201")
        gate_path = os.path.join(wt, ".amase", "test-gate.sh")
        with open(gate_path, "w", encoding="utf-8") as f:
            f.write(
                "#!/usr/bin/env bash\n"
                "echo 'stdout before failure'\n"
                "echo 'AssertionError: expected 200 got 500' >&2\n"
                "exit 1\n"
            )
        os.chmod(gate_path, 0o755)

        res = self._run_settle("TASK-201")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("stdout before failure", res.stdout)
        self.assertIn("AssertionError: expected 200 got 500", res.stderr)

        reason_file = os.path.join(self.repo_dir, ".amase", "failures", "TASK-201.reason")
        log_file = os.path.join(self.repo_dir, ".amase", "failures", "TASK-201.log")
        attempt_log = os.path.join(self.repo_dir, ".amase", "failures", "TASK-201.attempt-1.log")
        self.assertTrue(os.path.isfile(reason_file))
        self.assertTrue(os.path.isfile(log_file))
        self.assertTrue(os.path.isfile(attempt_log))
        with open(reason_file, encoding="utf-8") as f:
            reason = f.read()
        self.assertIn("AssertionError: expected 200 got 500", reason)
        self.assertIn(attempt_log, reason)
        with open(attempt_log, encoding="utf-8") as f:
            attempt_output = f.read()
        self.assertIn("=== stdout ===\nstdout before failure", attempt_output)
        self.assertIn("=== stderr ===\nAssertionError: expected 200 got 500", attempt_output)

    def test_each_gate_failure_keeps_a_complete_attempt_log(self):
        wt = self._create_worktree("TASK-205")
        gate_path = os.path.join(wt, ".amase", "test-gate.sh")
        for attempt, detail in ((1, "first attempt"), (2, "second attempt")):
            with open(gate_path, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env bash\n"
                    f"echo 'stdout {detail}'\n"
                    f"echo 'stderr {detail}: AssertionError' >&2\n"
                    "exit 1\n"
                )
            os.chmod(gate_path, 0o755)
            res = self._run_settle("TASK-205")
            self.assertNotEqual(res.returncode, 0)

        failure_dir = os.path.join(self.repo_dir, ".amase", "failures")
        for attempt, detail in ((1, "first attempt"), (2, "second attempt")):
            with open(os.path.join(failure_dir, f"TASK-205.attempt-{attempt}.log"), encoding="utf-8") as f:
                output = f.read()
            self.assertIn(f"stdout {detail}", output)
            self.assertIn(f"stderr {detail}: AssertionError", output)

    def test_empty_diff_persists_concrete_governance_files_reason(self):
        wt = self._create_worktree("TASK-202")
        with open(os.path.join(wt, "README.md"), "w", encoding="utf-8") as f:
            f.write("only docs\n")
        subprocess.run(["git", "add", "README.md"], cwd=wt, check=True)
        subprocess.run(["git", "commit", "-m", "docs only"], cwd=wt, check=True, capture_output=True)

        res = self._run_settle("TASK-202")
        self.assertNotEqual(res.returncode, 0)
        reason_file = os.path.join(self.repo_dir, ".amase", "failures", "TASK-202.reason")
        self.assertTrue(os.path.isfile(reason_file))
        with open(reason_file, encoding="utf-8") as f:
            reason = f.read()
        self.assertIn("Empty diff", reason)
        self.assertIn("README.md", reason)

    def test_forbidden_scope_file_persists_concrete_reason(self):
        wt = self._create_worktree("TASK-203")
        with open(os.path.join(wt, ".amase", "scope.md"), "w", encoding="utf-8") as f:
            f.write("hacked scope\n")
        with open(os.path.join(wt, "app.py"), "w", encoding="utf-8") as f:
            f.write("print('ok')\n")
        subprocess.run(["git", "add", "."], cwd=wt, check=True)
        subprocess.run(["git", "commit", "-m", "touch scope"], cwd=wt, check=True, capture_output=True)

        res = self._run_settle("TASK-203")
        self.assertNotEqual(res.returncode, 0)
        reason_file = os.path.join(self.repo_dir, ".amase", "failures", "TASK-203.reason")
        self.assertTrue(os.path.isfile(reason_file))
        with open(reason_file, encoding="utf-8") as f:
            self.assertIn("Forbidden file changed: .amase/scope.md", f.read())

    def test_forbidden_amase_failures_file_persists_concrete_reason(self):
        wt = self._create_worktree("TASK-204")
        failures_dir = os.path.join(wt, ".amase", "failures")
        os.makedirs(failures_dir, exist_ok=True)
        with open(os.path.join(failures_dir, "TASK-204.reason"), "w", encoding="utf-8") as f:
            f.write("stale failure\n")
        with open(os.path.join(wt, "app.py"), "w", encoding="utf-8") as f:
            f.write("print('ok')\n")
        subprocess.run(["git", "add", "."], cwd=wt, check=True)
        subprocess.run(["git", "commit", "-m", "touch failures"], cwd=wt, check=True, capture_output=True)

        res = self._run_settle("TASK-204")
        self.assertNotEqual(res.returncode, 0)
        reason_file = os.path.join(self.repo_dir, ".amase", "failures", "TASK-204.reason")
        self.assertTrue(os.path.isfile(reason_file))
        with open(reason_file, encoding="utf-8") as f:
            self.assertIn(".amase/failures/", f.read())


if __name__ == "__main__":
    unittest.main()
