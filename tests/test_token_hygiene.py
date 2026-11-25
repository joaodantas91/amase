"""Unit tests for Backlog Archival and Prompt Token Audit Tooling (TASK-102)."""

import json
import os
import py_compile
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import archive_backlog  # noqa: E402
import token_audit  # noqa: E402

ARCHIVE_SCRIPT = os.path.join(SCRIPTS_DIR, "archive_backlog.py")
TOKEN_AUDIT_SCRIPT = os.path.join(SCRIPTS_DIR, "token_audit.py")


class TestExecutableAndSyntax(unittest.TestCase):
    """Verify scripts are executable and compile cleanly."""

    def test_archive_backlog_is_executable(self):
        self.assertTrue(
            os.access(ARCHIVE_SCRIPT, os.X_OK),
            f"{ARCHIVE_SCRIPT} must be executable",
        )

    def test_token_audit_is_executable(self):
        self.assertTrue(
            os.access(TOKEN_AUDIT_SCRIPT, os.X_OK),
            f"{TOKEN_AUDIT_SCRIPT} must be executable",
        )

    def test_scripts_compile_cleanly(self):
        py_compile.compile(ARCHIVE_SCRIPT, doraise=True)
        py_compile.compile(TOKEN_AUDIT_SCRIPT, doraise=True)


class TestArchiveBacklogCLI(unittest.TestCase):
    """Test CLI behavior of scripts/archive_backlog.py."""

    def test_help_exits_zero(self):
        res = subprocess.run(
            [sys.executable, ARCHIVE_SCRIPT, "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("AMASE Backlog Archival Engine", res.stdout)
        self.assertIn("--keep-recent", res.stdout)
        self.assertIn("--dry-run", res.stdout)

    def test_dry_run_leaves_files_untouched(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_file = os.path.join(tmpdir, "BACKLOG.md")
            archive_file = os.path.join(tmpdir, "BACKLOG_ARCHIVE.md")

            content = (
                "# Backlog\n\n"
                "- [x] **TASK-01: First**\n  - Goal: Done\n\n"
                "- [ ] **TASK-02: Second**\n  - Goal: Todo\n"
            )
            with open(backlog_file, "w", encoding="utf-8") as f:
                f.write(content)

            res = subprocess.run(
                [
                    sys.executable,
                    ARCHIVE_SCRIPT,
                    "--backlog", backlog_file,
                    "--archive", archive_file,
                    "--dry-run",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0)
            self.assertIn("[DRY-RUN]", res.stdout)
            self.assertIn("Archived 1 completed tasks", res.stdout)
            self.assertFalse(os.path.exists(archive_file))
            with open(backlog_file, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), content)

    def test_missing_backlog_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            missing = os.path.join(tmpdir, "NONEXISTENT.md")
            res = subprocess.run(
                [sys.executable, ARCHIVE_SCRIPT, "--backlog", missing],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Error: Backlog file not found", res.stderr)


class TestArchiveBacklogLogic(unittest.TestCase):
    """Test unit logic in archive_backlog module."""

    def test_parse_backlog_content_distinguishes_tasks(self):
        content = (
            "# AMASE Task Backlog\n\n"
            "Active and pending tasks.\n\n"
            "- [x] **TASK-01: Setup CI**\n  - Goal: CI setup\n  - Files: ci.yml\n\n"
            "- [ ] **TASK-02: Add feature**\n  - Goal: New feature\n"
        )
        header, tasks = archive_backlog.parse_backlog_content(content)
        self.assertIn("# AMASE Task Backlog", header)
        self.assertEqual(len(tasks), 2)
        self.assertEqual(tasks[0]["task_id"], "TASK-01")
        self.assertTrue(tasks[0]["is_completed"])
        self.assertEqual(tasks[1]["task_id"], "TASK-02")
        self.assertFalse(tasks[1]["is_completed"])

    def test_parse_backlog_content_no_header(self):
        content = "- [x] **TASK-01: Init**\n- [ ] **TASK-02: Next**\n"
        header, tasks = archive_backlog.parse_backlog_content(content)
        self.assertEqual(header, "")
        self.assertEqual(len(tasks), 2)

    def test_archive_backlog_moves_completed_and_preserves_active(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_file = os.path.join(tmpdir, "BACKLOG.md")
            archive_file = os.path.join(tmpdir, "BACKLOG_ARCHIVE.md")

            content = (
                "# AMASE Task Backlog\n\n"
                "- [x] **TASK-10: Finished task 10**\n  - Goal: Done\n\n"
                "- [x] **TASK-11: Finished task 11**\n  - Goal: Done\n\n"
                "- [ ] **TASK-12: Pending task 12**\n  - Goal: Waiting\n"
            )
            with open(backlog_file, "w", encoding="utf-8") as f:
                f.write(content)

            result = archive_backlog.archive_backlog(
                backlog_path=backlog_file,
                archive_path=archive_file,
            )
            self.assertTrue(result["success"])
            self.assertEqual(result["archived_count"], 2)
            self.assertEqual(result["active_count"], 1)

            # Check backlog content: only TASK-12 remains
            with open(backlog_file, "r", encoding="utf-8") as f:
                new_backlog = f.read()
            self.assertIn("TASK-12", new_backlog)
            self.assertNotIn("TASK-10", new_backlog)
            self.assertNotIn("TASK-11", new_backlog)
            self.assertIn("# AMASE Task Backlog", new_backlog)

            # Check archive content: TASK-10 and TASK-11 present
            with open(archive_file, "r", encoding="utf-8") as f:
                archive_text = f.read()
            self.assertIn("TASK-10", archive_text)
            self.assertIn("TASK-11", archive_text)
            self.assertNotIn("TASK-12", archive_text)
            self.assertIn(archive_backlog.DEFAULT_ARCHIVE_HEADER.strip(), archive_text)

    def test_archive_backlog_appends_without_duplication(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_file = os.path.join(tmpdir, "BACKLOG.md")
            archive_file = os.path.join(tmpdir, "BACKLOG_ARCHIVE.md")

            # Seed archive with TASK-01
            with open(archive_file, "w", encoding="utf-8") as f:
                f.write("# Archive\n\n- [x] **TASK-01: Old**\n")

            # Backlog contains TASK-01 (already archived) and TASK-02 (newly completed)
            backlog_content = (
                "- [x] **TASK-01: Old**\n\n"
                "- [x] **TASK-02: New finished**\n\n"
                "- [ ] **TASK-03: Active**\n"
            )
            with open(backlog_file, "w", encoding="utf-8") as f:
                f.write(backlog_content)

            result = archive_backlog.archive_backlog(
                backlog_path=backlog_file,
                archive_path=archive_file,
            )
            self.assertTrue(result["success"])
            self.assertEqual(result["archived_count"], 2)
            self.assertEqual(result["newly_written_to_archive"], 1)

            with open(archive_file, "r", encoding="utf-8") as f:
                archive_text = f.read()
            # TASK-01 appears only once
            self.assertEqual(archive_text.count("TASK-01"), 1)
            self.assertIn("TASK-02", archive_text)

    def test_archive_backlog_keep_recent(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_file = os.path.join(tmpdir, "BACKLOG.md")
            archive_file = os.path.join(tmpdir, "BACKLOG_ARCHIVE.md")

            content = (
                "- [x] **TASK-01: Old 1**\n\n"
                "- [x] **TASK-02: Old 2**\n\n"
                "- [x] **TASK-03: Recent**\n\n"
                "- [ ] **TASK-04: Pending**\n"
            )
            with open(backlog_file, "w", encoding="utf-8") as f:
                f.write(content)

            result = archive_backlog.archive_backlog(
                backlog_path=backlog_file,
                archive_path=archive_file,
                keep_recent=1,
            )
            self.assertTrue(result["success"])
            self.assertEqual(result["archived_count"], 2)
            self.assertEqual(result["kept_completed_count"], 1)
            self.assertEqual(result["active_count"], 1)

            with open(backlog_file, "r", encoding="utf-8") as f:
                backlog_text = f.read()
            self.assertIn("TASK-03", backlog_text)
            self.assertIn("TASK-04", backlog_text)
            self.assertNotIn("TASK-01", backlog_text)
            self.assertNotIn("TASK-02", backlog_text)

    def test_archive_backlog_no_completed_tasks(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_file = os.path.join(tmpdir, "BACKLOG.md")
            archive_file = os.path.join(tmpdir, "BACKLOG_ARCHIVE.md")
            content = "- [ ] **TASK-01: Only active**\n"
            with open(backlog_file, "w", encoding="utf-8") as f:
                f.write(content)

            result = archive_backlog.archive_backlog(
                backlog_path=backlog_file,
                archive_path=archive_file,
            )
            self.assertTrue(result["success"])
            self.assertEqual(result["archived_count"], 0)
            self.assertFalse(os.path.exists(archive_file))


class TestTokenAuditCLI(unittest.TestCase):
    """Test CLI behavior of scripts/token_audit.py."""

    def test_help_exits_zero(self):
        res = subprocess.run(
            [sys.executable, TOKEN_AUDIT_SCRIPT, "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("AMASE Prompt Token Audit Engine", res.stdout)
        self.assertIn("--max-bytes", res.stdout)
        self.assertIn("--strict", res.stdout)
        self.assertIn("--json", res.stdout)

    def test_json_output_format(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = os.path.join(tmpdir, "sample.md")
            with open(test_file, "w", encoding="utf-8") as f:
                f.write("# Sample Prompt\nTerse instruction.\n")

            res = subprocess.run(
                [
                    sys.executable,
                    TOKEN_AUDIT_SCRIPT,
                    "--files", test_file,
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0)
            data = json.loads(res.stdout)
            self.assertIn("total_files", data)
            self.assertEqual(data["total_files"], 1)
            self.assertEqual(data["bloated_count"], 0)
            self.assertTrue(data["passed"])

    def test_strict_mode_fails_on_bloat(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            bloated_file = os.path.join(tmpdir, "bloated.md")
            with open(bloated_file, "w", encoding="utf-8") as f:
                f.write("A" * 5000)

            res = subprocess.run(
                [
                    sys.executable,
                    TOKEN_AUDIT_SCRIPT,
                    "--files", bloated_file,
                    "--max-bytes", "1000",
                    "--strict",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res.returncode, 0)


class TestTokenAuditLogic(unittest.TestCase):
    """Test unit logic in token_audit module."""

    def test_estimate_tokens(self):
        self.assertEqual(token_audit.estimate_tokens(""), 0)
        self.assertEqual(token_audit.estimate_tokens("abcd"), 1)
        self.assertEqual(token_audit.estimate_tokens("abcde"), 2)
        self.assertEqual(token_audit.estimate_tokens("a" * 400), 100)

    def test_prune_content_removes_comments_and_collapses_whitespace(self):
        raw = (
            "# Header\n\n\n"
            "<!-- This is a comment -->\n"
            "Some text with trailing spaces.   \n\n\n\n"
            "Another line.\n"
        )
        pruned = token_audit.prune_content(raw)
        self.assertNotIn("<!--", pruned)
        self.assertNotIn("comment", pruned)
        self.assertIn("# Header\n\nSome text with trailing spaces.\n\nAnother line.", pruned)

    def test_audit_file_detects_bloat(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            fp = os.path.join(tmpdir, "test.md")
            with open(fp, "w", encoding="utf-8") as f:
                f.write("X" * 4000)

            res = token_audit.audit_file(fp, max_bytes=3072, max_tokens=768)
            self.assertTrue(res["bloated"])
            self.assertEqual(res["status"], "BLOAT")
            self.assertIn("size 4000B > 3072B", res["reason"])

    def test_format_table_renders_summary(self):
        results = {
            "files": [
                {
                    "path": "personas/test.md",
                    "bytes": 500,
                    "tokens": 125,
                    "lines": 10,
                    "status": "OK",
                    "savings_tokens": 5,
                }
            ],
            "total_files": 1,
            "total_bytes": 500,
            "total_tokens": 125,
            "total_savings_bytes": 20,
            "total_savings_tokens": 5,
            "bloated_count": 0,
        }
        table = token_audit.format_table(results)
        self.assertIn("AMASE Prompt Token & Size Audit Report", table)
        self.assertIn("personas/test.md", table)
        self.assertIn("Total: 1 files", table)


if __name__ == "__main__":
    unittest.main()
