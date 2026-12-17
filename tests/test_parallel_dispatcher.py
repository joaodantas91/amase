#!/usr/bin/env python3
"""Unit tests for scripts/parallel_dispatcher.py parsing, batching, and dry-run."""

import os
import subprocess
import sys
import tempfile
import unittest

SCRIPTS_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "scripts")
)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import parallel_dispatcher  # noqa: E402

DISPATCHER_SCRIPT = os.path.join(SCRIPTS_DIR, "parallel_dispatcher.py")


SAMPLE_BACKLOG = """# Backlog

- [ ] **TASK-101: Parse backlog tasks**
  - **Goal:** Extract fields from pending tasks.
  - **Files:** `scripts/alpha.py`, `tests/test_alpha.py`
  - **Criteria:** Tests pass.

- [ ] **TASK-102: Add beta feature**
  - **Goal:** Implement beta.
  - **Files:** `scripts/beta.py`
  - **Criteria:** Gate exits 0.

- [x] **TASK-103: Already done**
  - **Goal:** Done task should be ignored.
  - **Files:** `scripts/ignored.py`

- [ ] **TASK-104: Touch alpha too**
  - **Goal:** Conflicts with TASK-101.
  - **Files:** `scripts/alpha.py`, `scripts/gamma.py`
  - **Criteria:** All tests pass.

- [ ] **TASK-105: Broad unspecified scope**
  - **Goal:** No files means conservative conflict.
"""


class TestParsePendingTasks(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.backlog = os.path.join(self.tmpdir.name, "BACKLOG.md")
        with open(self.backlog, "w", encoding="utf-8") as f:
            f.write(SAMPLE_BACKLOG)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_parses_required_fields_and_skips_completed(self):
        tasks = parallel_dispatcher.parse_pending_tasks(self.backlog)
        ids = [t["task_id"] for t in tasks]
        self.assertEqual(ids, ["TASK-101", "TASK-102", "TASK-104", "TASK-105"])

        first = tasks[0]
        self.assertIn("Parse backlog tasks", first["title"])
        self.assertEqual(first["goal"], "Extract fields from pending tasks.")
        self.assertEqual(
            set(first["files"]), {"scripts/alpha.py", "tests/test_alpha.py"}
        )
        self.assertEqual(first["criteria"], "Tests pass.")

        second = tasks[1]
        self.assertEqual(second["files"], ["scripts/beta.py"])
        self.assertEqual(second["goal"], "Implement beta.")

        broad = tasks[3]
        self.assertEqual(broad["files"], [])
        self.assertEqual(broad["goal"], "No files means conservative conflict.")

    def test_missing_backlog_returns_empty_list(self):
        missing = os.path.join(self.tmpdir.name, "DOES_NOT_EXIST.md")
        self.assertEqual(parallel_dispatcher.parse_pending_tasks(missing), [])


class TestConflictBatching(unittest.TestCase):
    def _task(self, task_id, files):
        return {"task_id": task_id, "title": task_id, "files": files}

    def test_have_file_conflicts(self):
        a = self._task("A", ["scripts/a.py", "scripts/shared.py"])
        b = self._task("B", ["scripts/b.py"])
        c = self._task("C", ["scripts/shared.py"])
        unspecified = self._task("D", [])
        self.assertFalse(parallel_dispatcher.have_file_conflicts(a, b))
        self.assertTrue(parallel_dispatcher.have_file_conflicts(a, c))
        self.assertTrue(parallel_dispatcher.have_file_conflicts(a, unspecified))
        self.assertTrue(parallel_dispatcher.have_file_conflicts(unspecified, b))

    def test_compute_non_conflicting_batches(self):
        tasks = [
            self._task("T1", ["scripts/a.py"]),
            self._task("T2", ["scripts/b.py"]),
            self._task("T3", ["scripts/a.py"]),
            self._task("T4", ["scripts/c.py"]),
        ]
        batches = parallel_dispatcher.compute_non_conflicting_batches(tasks, max_parallel=2)
        self.assertEqual(
            [[t["task_id"] for t in batch] for batch in batches],
            [["T1", "T2"], ["T3", "T4"]],
        )

    def test_max_parallel_caps_batch_size(self):
        tasks = [self._task(f"T{i}", [f"scripts/f{i}.py"]) for i in range(5)]
        batches = parallel_dispatcher.compute_non_conflicting_batches(tasks, max_parallel=2)
        self.assertEqual([len(batch) for batch in batches], [2, 2, 1])

    def test_unspecified_scope_tasks_never_share_batch(self):
        tasks = [
            self._task("T1", []),
            self._task("T2", ["scripts/a.py"]),
            self._task("T3", []),
        ]
        batches = parallel_dispatcher.compute_non_conflicting_batches(tasks, max_parallel=2)
        self.assertTrue(all(len(batch) == 1 for batch in batches))
        self.assertEqual(len(batches), 3)


class TestDryRunMain(unittest.TestCase):
    def _write_repo(self, content):
        tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(tmpdir.cleanup)
        with open(os.path.join(tmpdir.name, "BACKLOG.md"), "w", encoding="utf-8") as f:
            f.write(content)
        return tmpdir.name

    def test_dry_run_exits_zero_and_prints_plan_without_execution(self):
        repo_dir = self._write_repo(SAMPLE_BACKLOG)
        result = subprocess.run(
            [sys.executable, DISPATCHER_SCRIPT, "--repo", repo_dir, "--dry-run"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertIn("Pending Tasks: 4", result.stdout)
        self.assertIn("Dry-run complete", result.stdout)
        self.assertIn("TASK-101", result.stdout)
        self.assertIn("TASK-102", result.stdout)
        self.assertIn("TASK-105", result.stdout)
        self.assertNotIn("TASK-103", result.stdout)
        self.assertFalse(os.path.exists(os.path.join(repo_dir, ".worktrees")))

    def test_missing_backlog_exits_one(self):
        repo_dir = self._write_repo("")
        os.remove(os.path.join(repo_dir, "BACKLOG.md"))
        result = subprocess.run(
            [sys.executable, DISPATCHER_SCRIPT, "--repo", repo_dir, "--dry-run"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("BACKLOG.md not found", result.stdout)

    def test_no_pending_tasks_exits_zero(self):
        repo_dir = self._write_repo(
            "# Backlog\n\n- [x] **TASK-1: Done**\n  - **Files:** `scripts/done.py`\n"
        )
        result = subprocess.run(
            [sys.executable, DISPATCHER_SCRIPT, "--repo", repo_dir, "--dry-run"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("No pending [ ] tasks found", result.stdout)


if __name__ == "__main__":
    unittest.main()
