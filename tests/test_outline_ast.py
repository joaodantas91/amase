#!/usr/bin/env python3
"""Unit tests for scripts/outline-ast.py symbol grouping and noise filtering."""

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUTLINE_SCRIPT = os.path.join(REPO_ROOT, "scripts", "outline-ast.py")

_spec = importlib.util.spec_from_file_location("outline_ast", OUTLINE_SCRIPT)
assert _spec is not None and _spec.loader is not None
outline_ast = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(outline_ast)


class TestOutlineAst(unittest.TestCase):
    """Tests for grouped output and noise filtering in outline-ast.py."""

    def _run_cli(self, *args, cwd=None):
        return subprocess.run(
            [sys.executable, OUTLINE_SCRIPT, *args],
            cwd=cwd,
            capture_output=True,
            text=True,
        )

    def _write_file(self, root, rel_path, content):
        full_path = os.path.join(root, rel_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        return full_path

    def test_include_symbols_only_groups_under_single_file_header(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._write_file(
                tmpdir,
                "pkg/sample.py",
                (
                    "PUBLIC_CONST = 42\n"
                    "\n"
                    "class Widget:\n"
                    "    def render(self):\n"
                    "        pass\n"
                    "\n"
                    "def helper():\n"
                    "    return 1\n"
                ),
            )
            proc = self._run_cli(".", "--include-symbols-only", cwd=tmpdir)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            lines = proc.stdout.splitlines()
            header_lines = [line for line in lines if line == "pkg/sample.py:"]
            self.assertEqual(len(header_lines), 1)
            self.assertEqual(
                lines,
                [
                    "pkg/sample.py:",
                    "  PUBLIC_CONST (L1)",
                    "  class Widget (L3)",
                    "    def render(self) (L4)",
                    "  def helper() (L7)",
                    "# 4 symbols",
                ],
            )

    def test_skips_private_underscore_constants(self):
        src = (
            "PUBLIC_VAL = 1\n"
            "_PRIVATE_RE = 'abc'\n"
            "__DUNDER_CONST__ = 2\n"
            "_ANNOTATED_PRIV: int = 3\n"
            "PUBLIC_ANN: str = 'ok'\n"
            "def _private_fn():\n"
            "    pass\n"
        )
        syms = outline_ast.outline_python(src)
        self.assertEqual(
            syms,
            [
                "PUBLIC_VAL  L1",
                "PUBLIC_ANN  L5",
                "def _private_fn()  L6",
            ],
        )

    def test_skips_tests_dir_when_target_files_and_filter_unset(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._write_file(tmpdir, "src/app.py", "def run_app():\n    pass\n")
            self._write_file(tmpdir, "tests/test_app.py", "def test_run_app():\n    pass\n")

            proc = self._run_cli(".", "--include-symbols-only", cwd=tmpdir)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("src/app.py:", proc.stdout)
            self.assertIn("  def run_app() (L1)", proc.stdout)
            self.assertNotIn("tests/test_app.py", proc.stdout)
            self.assertNotIn("test_run_app", proc.stdout)

    def test_includes_tests_dir_when_target_files_set(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._write_file(tmpdir, "src/app.py", "def run_app():\n    pass\n")
            self._write_file(tmpdir, "tests/test_app.py", "def test_run_app():\n    pass\n")

            proc = self._run_cli(".", "--include-symbols-only", "--target-files", "tests/*.py", cwd=tmpdir)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("tests/test_app.py:", proc.stdout)
            self.assertIn("  def test_run_app() (L1)", proc.stdout)
            self.assertNotIn("src/app.py", proc.stdout)

    def test_includes_tests_dir_when_filter_set(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._write_file(tmpdir, "src/app.py", "def run_app():\n    pass\n")
            self._write_file(tmpdir, "tests/test_app.py", "def test_run_app():\n    pass\n")

            proc = self._run_cli(".", "--include-symbols-only", "--filter", "test_run", cwd=tmpdir)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("tests/test_app.py:", proc.stdout)
            self.assertIn("  def test_run_app() (L1)", proc.stdout)

    def test_direct_tests_target_is_not_skipped(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._write_file(tmpdir, "tests/test_app.py", "def test_run_app():\n    pass\n")

            proc = self._run_cli("tests", "--include-symbols-only", cwd=tmpdir)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("tests/test_app.py:", proc.stdout)
            self.assertIn("  def test_run_app() (L1)", proc.stdout)


if __name__ == "__main__":
    unittest.main()
