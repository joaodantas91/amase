"""Unit tests for AMASE Reviewer Persona Runner (TASK-19)."""

import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")

if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import reviewer


class TestReviewerPersonaAndFiles(unittest.TestCase):
    """Tests persona loading, diff collection, and safe file snippet collection."""

    def test_load_reviewer_persona_reads_default(self):
        content = reviewer.load_reviewer_persona()
        self.assertIn("Senior Reviewer", content)
        self.assertIn("APPROVED:", content)

    def test_load_reviewer_persona_fallback_when_missing(self):
        content = reviewer.load_reviewer_persona("/nonexistent/path/reviewer.md")
        self.assertIn("Senior Reviewer", content)
        self.assertIn("REJECTED:", content)

    def test_collect_file_snippets_blocks_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            safe_file = os.path.join(tmpdir, "app.py")
            with open(safe_file, "w", encoding="utf-8") as f:
                f.write("def ok():\n    return 1\n")

            outside_dir = os.path.dirname(tmpdir)
            outside_file = os.path.join(outside_dir, "secret.txt")
            rel_escape = os.path.relpath(outside_file, tmpdir)

            snippets = reviewer.collect_file_snippets(
                tmpdir, ["app.py", rel_escape, "missing.py"]
            )
            self.assertIn("### FILE: app.py", snippets)
            self.assertIn("def ok():", snippets)
            self.assertNotIn("secret.txt", snippets)
            self.assertNotIn("missing.py", snippets)

    def test_collect_diff_handles_non_git_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            diff = reviewer.collect_diff(tmpdir, base_ref="HEAD~1")
            self.assertEqual(diff, "")


class TestReviewerPromptBuilder(unittest.TestCase):
    """Tests prompt formatting and truncation bounds."""

    def test_build_review_prompt_includes_gates_and_inputs(self):
        prompt = reviewer.build_review_prompt(
            diff="+ x = 1",
            files_context="### FILE: scripts/a.py\nprint(1)",
        )
        self.assertIn("Design Token Compliance", prompt)
        self.assertIn("Zero Trivial / Cosmetic Tests", prompt)
        self.assertIn("Code & Strict Language Type Hygiene", prompt)
        self.assertIn("+ x = 1", prompt)
        self.assertIn("### FILE: scripts/a.py", prompt)
        self.assertIn("APPROVED:", prompt)
        self.assertIn("REJECTED:", prompt)
        self.assertIn(f"at most {reviewer.MAX_FINDINGS}", prompt)

    def test_build_review_prompt_truncates_oversized_diff(self):
        oversized = "Z" * (reviewer.MAX_DIFF_CHARS + 500)
        prompt = reviewer.build_review_prompt(diff=oversized)
        self.assertIn("Z" * reviewer.MAX_DIFF_CHARS, prompt)
        self.assertNotIn("Z" * (reviewer.MAX_DIFF_CHARS + 1), prompt)


class TestReviewerVerdictParser(unittest.TestCase):
    """Tests parsing of APPROVED and REJECTED output contracts."""

    def test_parse_approved_verdict(self):
        verdict = reviewer.parse_review_verdict(
            "APPROVED: Minimal diff, tests cover behavior cleanly."
        )
        self.assertTrue(verdict["approved"])
        self.assertEqual(verdict["status"], "approved")
        self.assertEqual(verdict["violations"], [])
        self.assertIn("Minimal diff", verdict["summary"])

    def test_parse_rejected_verdict_sorts_and_deduplicates(self):
        raw = (
            "- REJECTED: [P2|MEDIUM] Duplicated helper at scripts/b.py:20\n"
            "REJECTED: [P0|HIGH] Unchecked cast at scripts/a.py:10\n"
            "REJECTED: [P0|HIGH] Unchecked cast at scripts/a.py:10\n"
            "REJECTED: [P1|LOW] Invalid zero line at scripts/c.py:0\n"
        )
        verdict = reviewer.parse_review_verdict(raw)
        self.assertFalse(verdict["approved"])
        self.assertEqual(verdict["status"], "rejected")
        self.assertEqual(len(verdict["violations"]), 2)
        self.assertEqual(verdict["violations"][0]["priority"], "P0")
        self.assertEqual(verdict["violations"][0]["file_line"], "scripts/a.py:10")
        self.assertEqual(verdict["violations"][1]["priority"], "P2")

    def test_parse_empty_or_unrecognized_verdict_fails_closed(self):
        empty = reviewer.parse_review_verdict("")
        self.assertFalse(empty["approved"])
        self.assertEqual(empty["status"], "rejected")

        unknown = reviewer.parse_review_verdict("Looks okay I guess")
        self.assertFalse(unknown["approved"])
        self.assertEqual(unknown["status"], "rejected")

    def test_parse_rejected_caps_findings_at_8_prioritizing_p0(self):
        self.assertEqual(reviewer.MAX_FINDINGS, 8)
        lines = [
            f"REJECTED: [P3|LOW] Minor   nit {i} at scripts/low_{i}.py:{i + 1}"
            for i in range(6)
        ] + [
            f"REJECTED: [P0|HIGH] Critical bug {i} at scripts/crit_{i}.py:{i + 1}"
            for i in range(4)
        ]
        verdict = reviewer.parse_review_verdict("\n".join(lines))
        self.assertFalse(verdict["approved"])
        self.assertEqual(len(verdict["violations"]), 8)
        p0_count = sum(1 for v in verdict["violations"] if v["priority"] == "P0")
        self.assertEqual(p0_count, 4)
        self.assertEqual(verdict["violations"][4]["rule"], "Minor nit 0")


class TestReviewerRunnerAndCLI(unittest.TestCase):
    """Tests run_review orchestration, telemetry, and CLI exit codes."""

    @patch("reviewer.query_fleet")
    def test_run_review_dry_run_skips_fleet(self, mock_query):
        with tempfile.TemporaryDirectory() as tmpdir:
            verdict = reviewer.run_review(tmpdir, dry_run=True)
        self.assertTrue(verdict["approved"])
        self.assertEqual(verdict["status"], "dry-run")
        self.assertIn("DIFF TO REVIEW:", verdict["prompt"])
        mock_query.assert_not_called()

    @patch("reviewer.record_telemetry")
    @patch("reviewer.get_last_usage", return_value={"model": "test-model", "tokens_in": 10, "tokens_out": 5})
    @patch("reviewer.query_fleet", return_value="APPROVED: All gates satisfied.")
    def test_run_review_approved_records_telemetry(self, mock_query, _mock_usage, mock_telemetry):
        with tempfile.TemporaryDirectory() as tmpdir:
            verdict = reviewer.run_review(tmpdir)
        self.assertTrue(verdict["approved"])
        self.assertEqual(verdict["status"], "approved")
        mock_query.assert_called_once()
        mock_telemetry.assert_called_once()
        _, kwargs = mock_telemetry.call_args
        self.assertEqual(kwargs["role"], "reviewer")
        self.assertEqual(kwargs["status"], "approved")

    @patch("reviewer.query_fleet", side_effect=RuntimeError("Fleet unavailable"))
    def test_run_review_handles_fleet_exception(self, _mock_query):
        with tempfile.TemporaryDirectory() as tmpdir:
            verdict = reviewer.run_review(tmpdir)
        self.assertFalse(verdict["approved"])
        self.assertEqual(verdict["status"], "error")
        self.assertIn("Fleet unavailable", verdict["summary"])

    @patch("reviewer.query_fleet", return_value="REJECTED: [P0|HIGH] Missing test at scripts/x.py:12")
    @patch("reviewer.get_last_usage", return_value={})
    @patch("reviewer.record_telemetry")
    def test_main_exits_nonzero_on_rejection_and_supports_json(self, _mock_tel, _mock_usage, _mock_query):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = reviewer.main(["--repo", REPO_ROOT, "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(buf.getvalue())
        self.assertFalse(payload["approved"])
        self.assertEqual(payload["violations"][0]["file_line"], "scripts/x.py:12")
        self.assertEqual(len(buf.getvalue().strip().splitlines()), 1)

    def test_main_caps_plain_output_at_max_findings(self):
        lines = "\n".join(
            f"REJECTED: [P1|MEDIUM] Issue {i} at scripts/f_{i}.py:{i + 1}"
            for i in range(12)
        )
        buf = io.StringIO()
        with (
            patch("reviewer.query_fleet", return_value=lines),
            patch("reviewer.get_last_usage", return_value={}),
            patch("reviewer.record_telemetry"),
            redirect_stdout(buf),
        ):
            code = reviewer.main(["--repo", REPO_ROOT])
        self.assertEqual(code, 1)
        out_lines = buf.getvalue().strip().splitlines()
        self.assertEqual(len(out_lines), reviewer.MAX_FINDINGS)

    def test_main_dry_run_exits_zero(self):
        buf = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(err):
            code = reviewer.main(["--repo", REPO_ROOT, "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("OUTPUT CONTRACT:", buf.getvalue())


def _load_prune_prompt():
    script_path = os.path.join(SCRIPTS_DIR, "prune-prompt.py")
    spec = importlib.util.spec_from_file_location("prune_prompt_mod", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestPrunePromptNocompress(unittest.TestCase):
    """Tests nocompress block preservation in scripts/prune-prompt.py."""

    def test_preserves_nocompress_blocks_while_pruning_surrounding_content(self):
        prune_mod = _load_prune_prompt()
        nocompress_block = (
            "<!-- nocompress -->\n"
            "keep trailing spaces   \n"
            "\n\n\n"
            "<!-- keep inner comment -->\n"
            "<!-- /nocompress -->"
        )
        raw = (
            "# Title   \n"
            "<!-- remove outside comment -->\n"
            "\n\n\n"
            f"{nocompress_block}\n"
            "\n\n\n"
            "Footer   \n"
        )
        pruned = prune_mod.prune_prompt(raw)
        self.assertIn(nocompress_block, pruned)
        self.assertNotIn("remove outside comment", pruned)
        self.assertIn("# Title\n\n", pruned)
        self.assertTrue(pruned.endswith("Footer"))

    def test_preserves_multiple_nocompress_blocks(self):
        prune_mod = _load_prune_prompt()
        block_one = "<!-- nocompress -->first   block\n\n\nline<!-- /nocompress -->"
        block_two = "<!--nocompress-->second\n\n\nblock<!--/nocompress-->"
        raw = f"{block_one}\n<!-- strip -->\n\n\n{block_two}\n"
        pruned = prune_mod.prune_prompt(raw)
        self.assertIn(block_one, pruned)
        self.assertIn(block_two, pruned)
        self.assertNotIn("strip", pruned)


if __name__ == "__main__":
    unittest.main()
