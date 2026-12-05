"""Unit tests for Sentinel Persona Runner (TASK-103)."""

import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")
SENTINEL_SCRIPT = os.path.join(SCRIPTS_DIR, "sentinel.py")

if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import sentinel


class TestSentinelDecoupling(unittest.TestCase):
    """Verifies removal of deprecated browser MV3 / DOM residual strings."""

    def test_no_deprecated_mv3_or_dom_strings_in_script(self):
        with open(SENTINEL_SCRIPT, "r", encoding="utf-8") as f:
            content = f.read()

        deprecated_tokens = [
            "chrome" + ".",
            "manifest" + ".json",
            "document" + ".getElementById",
            "Manifest V3",
            "DOM injection",
            "<all_urls>",
            "form autofill",
        ]
        for token in deprecated_tokens:
            self.assertNotIn(
                token.lower(),
                content.lower(),
                f"Deprecated string '{token}' found in scripts/sentinel.py",
            )

    def test_generic_heuristics_present(self):
        with open(SENTINEL_SCRIPT, "r", encoding="utf-8") as f:
            content = f.read()

        expected_generic_terms = [
            "Security & injection risks",
            "Prototype pollution",
            "Permission escalation",
            "PONYTAIL Rung 2",
            "Missing input/schema validation",
        ]
        for term in expected_generic_terms:
            self.assertIn(
                term,
                content,
                f"Expected generic heuristic '{term}' missing in scripts/sentinel.py",
            )


class TestSentinelPromptBuilder(unittest.TestCase):
    """Tests for build_audit_prompt function."""

    def test_build_audit_prompt_format(self):
        diff = "+ def calculate_total(): return 42"
        prompt = sentinel.build_audit_prompt(diff)

        self.assertIn("You are Sentinel. Audit this recent git diff for:", prompt)
        self.assertIn(diff, prompt)
        self.assertIn("- [CRITICAL] / [HIGH] / [MEDIUM] / [LOW] / [INFO]", prompt)
        self.assertIn("Core invariants verified clean", prompt)

    def test_build_audit_prompt_truncates_long_diff(self):
        long_diff = "A" * 5000
        prompt = sentinel.build_audit_prompt(long_diff)

        self.assertNotIn("A" * 4001, prompt)
        self.assertIn("A" * 4000, prompt)


class TestSentinelCli(unittest.TestCase):
    """Tests CLI behavior of scripts/sentinel.py."""

    def test_help_exits_zero(self):
        res = subprocess.run(
            [sys.executable, SENTINEL_SCRIPT, "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("AMASE Sentinel Persona Runner", res.stdout)

    def test_dry_run_exits_zero(self):
        res = subprocess.run(
            [sys.executable, SENTINEL_SCRIPT, "--dry-run"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("You are Sentinel. Audit this recent git diff for:", res.stdout)
        self.assertIn("Core invariants verified clean", res.stdout)


class TestSentinelAuditExecution(unittest.TestCase):
    """Tests run_audit execution, fleet interactions, and telemetry recording."""

    @patch("sentinel.record_telemetry")
    @patch("sentinel.get_last_usage", return_value={"model": "test-model", "tokens_in": 100, "tokens_out": 20})
    @patch("sentinel.query_fleet", return_value="Core invariants verified clean")
    @patch("subprocess.run")
    def test_run_audit_clean_status(self, mock_subp, mock_query, mock_usage, mock_telemetry):
        mock_subp.return_value = MagicMock(returncode=0, stdout="+ new feature line")

        result = sentinel.run_audit(REPO_ROOT, base_ref="HEAD~1")

        self.assertEqual(result, "Core invariants verified clean")
        mock_query.assert_called_once()
        mock_telemetry.assert_called_once()
        _, kwargs = mock_telemetry.call_args
        self.assertEqual(kwargs.get("status"), "clean")
        self.assertEqual(kwargs.get("role"), "sentinel")

    @patch("sentinel.record_telemetry")
    @patch("sentinel.get_last_usage", return_value={"model": "test-model", "tokens_in": 150, "tokens_out": 50})
    @patch(
        "sentinel.query_fleet",
        return_value="- [HIGH] scripts/app.py:12: Insecure deserialization found (Confidence: HIGH)",
    )
    @patch("subprocess.run")
    def test_run_audit_flagged_status(self, mock_subp, mock_query, mock_usage, mock_telemetry):
        mock_subp.return_value = MagicMock(returncode=0, stdout="+ pickle.loads(data)")

        result = sentinel.run_audit(REPO_ROOT, base_ref="HEAD~1")

        self.assertEqual(
            result,
            "- [HIGH] scripts/app.py:12: Insecure deserialization found (Confidence: HIGH)",
        )
        mock_telemetry.assert_called_once()
        _, kwargs = mock_telemetry.call_args
        self.assertEqual(kwargs.get("status"), "flagged")

    @patch("sentinel.query_fleet", side_effect=RuntimeError("Fleet connection failed"))
    @patch("subprocess.run")
    def test_run_audit_handles_exception_cleanly(self, mock_subp, mock_query):
        mock_subp.return_value = MagicMock(returncode=0, stdout="")

        result = sentinel.run_audit(REPO_ROOT, base_ref="HEAD~1")
        self.assertIsNone(result)


class TestSentinelFindingProcessing(unittest.TestCase):
    """Tests deterministic file:line filtering, deduplication, and cap of 8."""

    def test_filters_out_findings_without_valid_file_line(self):
        raw = "\n".join([
            "- [HIGH] Speculative issue without location (Confidence: HIGH)",
            "- [HIGH] See https://example.com:8080/docs for details",
            "- [LOW] scripts/zero.py:0: Zero line should be dropped",
            "- [HIGH] `scripts/foo.py:42`: Command injection via shell=True (Confidence: HIGH)",
            "- [MEDIUM] amase:100-105: Unquoted variable",
        ])
        findings = sentinel.process_findings(raw)

        self.assertEqual(len(findings), 2)
        self.assertEqual(findings[0]["file_line"], "scripts/foo.py:42")
        self.assertEqual(findings[1]["file_line"], "amase:100")

    def test_deduplicates_by_file_line_and_severity(self):
        raw = "\n".join([
            "- [HIGH] scripts/foo.py:42: First wording (Confidence: HIGH)",
            "- [HIGH] Scripts/Foo.py:42: Duplicate location and severity",
            "- [LOW] scripts/foo.py:42: Different severity on same line",
        ])
        findings = sentinel.process_findings(raw)

        self.assertEqual(len(findings), 2)
        self.assertEqual(findings[0]["severity"], "HIGH")
        self.assertIn("First wording", findings[0]["raw"])
        self.assertEqual(findings[1]["severity"], "LOW")

    def test_caps_findings_at_8_prioritizing_severity(self):
        lines = [
            f"- [LOW] scripts/low_{i}.py:{i + 1}: Low issue {i}" for i in range(6)
        ] + [
            f"- [CRITICAL] scripts/crit_{i}.py:{i + 1}: Critical issue {i}" for i in range(4)
        ]
        findings = sentinel.process_findings("\n".join(lines))

        self.assertEqual(len(findings), 8)
        self.assertEqual(sentinel.MAX_FINDINGS, 8)
        crit_count = sum(1 for f in findings if f["severity"] == "CRITICAL")
        self.assertEqual(crit_count, 4)


class TestSentinelApplyGating(unittest.TestCase):
    """Tests report-only default and --apply HIGH-confidence gating."""

    @patch("sentinel.record_telemetry")
    @patch("sentinel.get_last_usage", return_value={"model": "test-model", "tokens_in": 10, "tokens_out": 10})
    @patch(
        "sentinel.query_fleet",
        return_value="- [CRITICAL] scripts/a.py:10: TASK-SEC-901 RCE (Confidence: HIGH)",
    )
    @patch("subprocess.run")
    def test_report_only_default_does_not_write_files(
        self, mock_subp, mock_query, mock_usage, mock_telemetry
    ):
        mock_subp.return_value = MagicMock(returncode=0, stdout="+ diff")
        with tempfile.TemporaryDirectory() as tmpdir:
            audit_file = os.path.join(tmpdir, "AUDIT.md")
            backlog_file = os.path.join(tmpdir, "BACKLOG.md")
            with patch("sentinel.AUDIT_PATH", audit_file), patch(
                "sentinel.BACKLOG_PATH", backlog_file
            ):
                result = sentinel.run_audit(REPO_ROOT, base_ref="HEAD~1")

            self.assertIn("TASK-SEC-901", result)
            self.assertFalse(os.path.exists(audit_file))
            self.assertFalse(os.path.exists(backlog_file))

    @patch("sentinel.record_telemetry")
    @patch("sentinel.get_last_usage", return_value={"model": "test-model", "tokens_in": 10, "tokens_out": 10})
    @patch(
        "sentinel.query_fleet",
        return_value="\n".join([
            "- [CRITICAL] scripts/a.py:10: TASK-SEC-901 RCE (Confidence: HIGH)",
            "- [HIGH] scripts/b.py:20: TASK-SEC-902 Weak check (Confidence: MEDIUM)",
            "- [HIGH] scripts/c.py:30: TASK-SEC-903 Speculative (Confidence: LOW)",
            "- [HIGH] scripts/d.py:40: TASK-SEC-904 Missing confidence",
        ]),
    )
    @patch("subprocess.run")
    def test_apply_writes_audit_and_gates_backlog_to_high_confidence(
        self, mock_subp, mock_query, mock_usage, mock_telemetry
    ):
        mock_subp.return_value = MagicMock(returncode=0, stdout="+ diff")
        with tempfile.TemporaryDirectory() as tmpdir:
            audit_file = os.path.join(tmpdir, "AUDIT.md")
            backlog_file = os.path.join(tmpdir, "BACKLOG.md")
            with patch("sentinel.AUDIT_PATH", audit_file), patch(
                "sentinel.BACKLOG_PATH", backlog_file
            ):
                sentinel.run_audit(REPO_ROOT, base_ref="HEAD~1", apply=True)

            self.assertTrue(os.path.exists(audit_file))
            self.assertTrue(os.path.exists(backlog_file))
            with open(backlog_file, "r", encoding="utf-8") as f:
                backlog_content = f.read()
            self.assertIn("TASK-SEC-901", backlog_content)
            self.assertNotIn("TASK-SEC-902", backlog_content)
            self.assertNotIn("TASK-SEC-903", backlog_content)
            self.assertNotIn("TASK-SEC-904", backlog_content)

    @patch("sentinel.record_telemetry")
    @patch("sentinel.get_last_usage", return_value={"model": "test-model", "tokens_in": 10, "tokens_out": 10})
    @patch(
        "sentinel.query_fleet",
        return_value="- [HIGH] Ungrounded finding without file or line (Confidence: HIGH)",
    )
    @patch("subprocess.run")
    def test_ungrounded_only_findings_become_clean(
        self, mock_subp, mock_query, mock_usage, mock_telemetry
    ):
        mock_subp.return_value = MagicMock(returncode=0, stdout="+ diff")
        result = sentinel.run_audit(REPO_ROOT, base_ref="HEAD~1")

        self.assertEqual(result, "Core invariants verified clean")
        _, kwargs = mock_telemetry.call_args
        self.assertEqual(kwargs.get("status"), "clean")

    def test_cli_help_includes_apply_flag(self):
        res = subprocess.run(
            [sys.executable, SENTINEL_SCRIPT, "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("--apply", res.stdout)


if __name__ == "__main__":
    unittest.main()
