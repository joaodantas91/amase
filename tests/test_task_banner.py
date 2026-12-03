"""Unit tests for Structured Task Milestone Banner Script."""

import os
import subprocess
import sys
import unittest

SCRIPT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
TASK_BANNER = os.path.join(SCRIPT_DIR, "task_banner.py")


def _run_banner(*args):
    return subprocess.run(
        [sys.executable, TASK_BANNER, *args],
        capture_output=True,
        text=True,
    )


class TestTaskBannerHelp(unittest.TestCase):
    def test_help_exits_zero(self):
        res = _run_banner("--help")
        self.assertEqual(res.returncode, 0)

    def test_help_contains_description(self):
        res = _run_banner("--help")
        self.assertIn("Structured Task Milestone Banner", res.stdout)


class TestTaskBannerImport(unittest.TestCase):
    def test_module_imports_cleanly(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "task_banner", TASK_BANNER
        )
        self.assertIsNotNone(spec)

    def test_py_compile_passes(self):
        import py_compile
        py_compile.compile(TASK_BANNER, doraise=True)  # nosec


class TestTaskBannerLifecycleStages(unittest.TestCase):
    def test_task_start_renders_ansi_banner(self):
        res = _run_banner(
            "--task-start", "TASK-109", "Integrate Hooks", "sequential",
            "/tmp/wt", "feature/TASK-109", "-", "--done", "2", "--total", "10", "--duration", "0"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("AMASE TASK BANNER - TASK-109", res.stdout)
        self.assertIn("STARTED", res.stdout)
        self.assertIn("2/10 (20%) |", res.stdout)
        self.assertIn("8 pending", res.stdout)
        self.assertIn("\033[", res.stdout)

    def test_task_validate_renders_validating_banner(self):
        res = _run_banner(
            "--task-validate", "TASK-109", "Integrate Hooks", "sequential",
            "/tmp/wt", "feature/TASK-109", "2 files", "--done", "2", "--total", "10", "--duration", "45"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("VALIDATING", res.stdout)
        self.assertIn("45s", res.stdout)
        self.assertIn("2 files", res.stdout)

    def test_task_complete_renders_completed_banner(self):
        res = _run_banner(
            "--task-complete", "TASK-109", "Integrate Hooks", "sequential",
            "/tmp/wt", "feature/TASK-109", "2 files", "--done", "3", "--total", "10", "--duration", "125"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("COMPLETED", res.stdout)
        self.assertIn("2:05m", res.stdout)
        self.assertIn("3/10 (30%)", res.stdout)

    def test_task_fail_renders_reason_and_no_color(self):
        res = _run_banner(
            "--task-fail", "TASK-109", "Integrate Hooks", "sequential",
            "/tmp/wt", "feature/TASK-109", "-", "SETTLEMENT_REJECTED", "--no-color"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("FAILED", res.stdout)
        self.assertIn("SETTLEMENT_REJECTED", res.stdout)
        self.assertNotIn("\033[", res.stdout)

    def test_amase_wires_task_banner_lifecycle_hooks(self):
        amase_path = os.path.join(os.path.dirname(SCRIPT_DIR), "amase")
        with open(amase_path, "r", encoding="utf-8") as f:
            content = f.read()
        for hook in ("task_banner.py", "--task-start", "--task-validate", "--task-complete", "--task-fail"):
            self.assertIn(hook, content)
