import os
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AMASE_BIN = os.path.join(REPO_ROOT, "amase")


class TestAmaseReorderSubcommand(unittest.TestCase):
    def test_amase_help_lists_reorder_subcommand(self):
        res = subprocess.run(
            [AMASE_BIN, "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        reorder_lines = [
            line for line in res.stdout.splitlines() if "amase reorder" in line
        ]
        self.assertTrue(
            reorder_lines, "amase --help missing reorder subcommand documentation"
        )

    def test_amase_reorder_help_forwards_to_archive_backlog(self):
        res = subprocess.run(
            [AMASE_BIN, "reorder", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("--reorder", res.stdout)
        self.assertIn("--dry-run", res.stdout)
        self.assertIn("--backlog", res.stdout)

    def test_amase_reorder_positional_dir_reorders_backlog(self):
        backlog_content = (
            "# Backlog\n\n"
            "- [ ] **TASK-01: Low priority**\n"
            "  - **Priority:** P3\n\n"
            "- [ ] **TASK-02: Blocked high priority**\n"
            "  - **Priority:** P0\n"
            "  - **Depends:** TASK-03\n\n"
            "- [ ] **TASK-03: Medium prerequisite**\n"
            "  - **Priority:** P2\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write(backlog_content)

            res = subprocess.run(
                [AMASE_BIN, "reorder", tmpdir],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Reordered 3 active tasks", res.stdout)

            with open(backlog_path, "r", encoding="utf-8") as f:
                updated = f.read()

            pos_03 = updated.index("TASK-03")
            pos_02 = updated.index("TASK-02")
            pos_01 = updated.index("TASK-01")
            self.assertLess(pos_03, pos_02)
            self.assertLess(pos_02, pos_01)

    def test_amase_reorder_cwd_and_dry_run_preserves_file(self):
        backlog_content = (
            "# Backlog\n\n"
            "- [ ] **TASK-01: Later**\n"
            "  - **Priority:** P3\n\n"
            "- [ ] **TASK-02: Earlier**\n"
            "  - **Priority:** P0\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write(backlog_content)

            res = subprocess.run(
                [AMASE_BIN, "reorder", "--dry-run"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("[DRY-RUN] Reordered 2 active tasks", res.stdout)

            with open(backlog_path, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), backlog_content)

    def test_amase_reorder_backlog_flag_and_cycle_error(self):
        cycle_content = (
            "# Backlog\n\n"
            "- [ ] **TASK-01: First**\n"
            "  - **Depends:** TASK-02\n\n"
            "- [ ] **TASK-02: Second**\n"
            "  - **Depends:** TASK-01\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            custom_backlog = os.path.join(tmpdir, "CUSTOM.md")
            with open(custom_backlog, "w", encoding="utf-8") as f:
                f.write(cycle_content)

            res = subprocess.run(
                [AMASE_BIN, "reorder", "--backlog", custom_backlog],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Dependency cycle detected", res.stderr)
            with open(custom_backlog, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), cycle_content)

    def test_amase_reorder_missing_backlog_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            res = subprocess.run(
                [AMASE_BIN, "reorder", tmpdir],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Backlog file not found", res.stderr)


if __name__ == "__main__":
    unittest.main()
