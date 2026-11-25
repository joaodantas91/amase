"""Unit tests for Sentinel Persona Runner (TASK-103)."""

import os
import subprocess
import sys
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
    @patch("sentinel.query_fleet", return_value="[HIGH] Insecure deserialization found")
    @patch("subprocess.run")
    def test_run_audit_flagged_status(self, mock_subp, mock_query, mock_usage, mock_telemetry):
        mock_subp.return_value = MagicMock(returncode=0, stdout="+ pickle.loads(data)")

        result = sentinel.run_audit(REPO_ROOT, base_ref="HEAD~1")

        self.assertEqual(result, "[HIGH] Insecure deserialization found")
        mock_telemetry.assert_called_once()
        _, kwargs = mock_telemetry.call_args
        self.assertEqual(kwargs.get("status"), "flagged")

    @patch("sentinel.query_fleet", side_effect=RuntimeError("Fleet connection failed"))
    @patch("subprocess.run")
    def test_run_audit_handles_exception_cleanly(self, mock_subp, mock_query):
        mock_subp.return_value = MagicMock(returncode=0, stdout="")

        result = sentinel.run_audit(REPO_ROOT, base_ref="HEAD~1")
        self.assertIsNone(result)


if __name__ == "__main__":
    unittest.main()
