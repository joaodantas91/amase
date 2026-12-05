#!/usr/bin/env python3
"""Unit tests for P0-P3 priority, Depends parsing, and cycle-safe reorder_backlog."""

import os
import subprocess
import sys
import tempfile
import unittest

SCRIPTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "scripts"))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import archive_backlog  # noqa: E402

ARCHIVE_SCRIPT = os.path.join(SCRIPTS_DIR, "archive_backlog.py")


class TestPriorityAndDependsParsing(unittest.TestCase):
    """Test P0-P3 priority and Depends: field parsing in parse_backlog_content."""

    def test_parses_inline_and_field_priorities(self):
        content = (
            "# Backlog\n\n"
            "- [ ] **TASK-01: [P3] Low inline**\n"
            "- [ ] **TASK-02: Critical task**\n  - **Priority:** P0\n"
            "- [ ] **TASK-03: (p1) Case insensitive**\n"
            "- [ ] **TASK-04: Default priority**\n"
        )
        _, tasks = archive_backlog.parse_backlog_content(content)
        self.assertEqual([t["priority"] for t in tasks], [3, 0, 1, archive_backlog.DEFAULT_PRIORITY])

    def test_parses_depends_formats_and_ignores_none(self):
        content = (
            "# Backlog\n\n"
            "- [ ] **TASK-01: Base**\n  - **Depends:** None\n\n"
            "- [ ] **TASK-02: Next**\n  - **Depends:** `TASK-01`, TASK-00\n\n"
            "- [ ] **TASK-03: Plain**\n  - Depends: TASK-01 TASK-02\n"
        )
        _, tasks = archive_backlog.parse_backlog_content(content)
        self.assertEqual(tasks[0]["depends"], [])
        self.assertEqual(tasks[1]["depends"], ["TASK-01", "TASK-00"])
        self.assertEqual(tasks[2]["depends"], ["TASK-01", "TASK-02"])


class TestReorderBacklog(unittest.TestCase):
    """Test cycle-safe reorder_backlog helper."""

    def test_reorders_by_priority_preserving_relative_order(self):
        content = (
            "# Backlog\n\n"
            "- [ ] **TASK-01: [P3] Low**\n"
            "- [ ] **TASK-02: [P1] High A**\n"
            "- [ ] **TASK-03: [P1] High B**\n"
            "- [ ] **TASK-04: [P0] Critical**\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog, "w", encoding="utf-8") as f:
                f.write(content)

            result = archive_backlog.reorder_backlog(backlog)
            self.assertTrue(result["success"])
            self.assertEqual(result["ordered_ids"], ["TASK-04", "TASK-02", "TASK-03", "TASK-01"])
            self.assertTrue(result["changed"])

            with open(backlog, "r", encoding="utf-8") as f:
                updated = f.read()
            _, tasks = archive_backlog.parse_backlog_content(updated)
            self.assertEqual([t["task_id"] for t in tasks], ["TASK-04", "TASK-02", "TASK-03", "TASK-01"])

    def test_respects_dependencies_over_priority(self):
        content = (
            "# Backlog\n\n"
            "- [ ] **TASK-01: [P0] Urgent but blocked**\n  - **Depends:** TASK-02\n\n"
            "- [ ] **TASK-02: [P3] Prerequisite**\n\n"
            "- [ ] **TASK-03: [P1] Independent high**\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog, "w", encoding="utf-8") as f:
                f.write(content)

            result = archive_backlog.reorder_backlog(backlog)
            self.assertTrue(result["success"])
            # TASK-03 (P1) runs first, then TASK-02 (P3), which unblocks TASK-01 (P0)
            self.assertEqual(result["ordered_ids"], ["TASK-03", "TASK-02", "TASK-01"])

    def test_completed_dependency_does_not_block_active_task(self):
        content = (
            "# Backlog\n\n"
            "- [x] **TASK-01: Done**\n\n"
            "- [ ] **TASK-02: [P2] Later**\n\n"
            "- [ ] **TASK-03: [P0] Unblocked**\n  - **Depends:** TASK-01\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog, "w", encoding="utf-8") as f:
                f.write(content)

            result = archive_backlog.reorder_backlog(backlog)
            self.assertTrue(result["success"])
            self.assertEqual(result["ordered_ids"], ["TASK-01", "TASK-03", "TASK-02"])

    def test_detects_cycle_and_leaves_file_untouched(self):
        content = (
            "# Backlog\n\n"
            "- [ ] **TASK-01: A**\n  - **Depends:** TASK-02\n\n"
            "- [ ] **TASK-02: B**\n  - **Depends:** TASK-01\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog, "w", encoding="utf-8") as f:
                f.write(content)

            result = archive_backlog.reorder_backlog(backlog)
            self.assertFalse(result["success"])
            self.assertIn("cycle", result["error"].lower())
            self.assertEqual(set(result["cycle"]), {"TASK-01", "TASK-02"})

            with open(backlog, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), content)

    def test_detects_self_dependency_cycle(self):
        content = "- [ ] **TASK-01: Self**\n  - **Depends:** TASK-01\n"
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog, "w", encoding="utf-8") as f:
                f.write(content)

            result = archive_backlog.reorder_backlog(backlog)
            self.assertFalse(result["success"])
            self.assertEqual(result["cycle"], ["TASK-01"])

    def test_dry_run_does_not_modify_file(self):
        content = (
            "- [ ] **TASK-01: [P3] Low**\n\n"
            "- [ ] **TASK-02: [P0] High**\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog, "w", encoding="utf-8") as f:
                f.write(content)

            result = archive_backlog.reorder_backlog(backlog, dry_run=True)
            self.assertTrue(result["success"])
            self.assertEqual(result["ordered_ids"], ["TASK-02", "TASK-01"])
            with open(backlog, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), content)

    def test_missing_file_returns_error(self):
        result = archive_backlog.reorder_backlog("/nonexistent/path/BACKLOG.md")
        self.assertFalse(result["success"])
        self.assertIn("not found", result["error"].lower())

    def test_cli_reorder_flag(self):
        content = (
            "- [ ] **TASK-01: [P2] Second**\n\n"
            "- [ ] **TASK-02: [P0] First**\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog, "w", encoding="utf-8") as f:
                f.write(content)

            res = subprocess.run(
                [sys.executable, ARCHIVE_SCRIPT, "--backlog", backlog, "--reorder"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            with open(backlog, "r", encoding="utf-8") as f:
                _, tasks = archive_backlog.parse_backlog_content(f.read())
            self.assertEqual([t["task_id"] for t in tasks], ["TASK-02", "TASK-01"])


if __name__ == "__main__":
    unittest.main()
