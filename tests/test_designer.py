"""Unit tests for Designer Persona Runner (TASK-177)."""

import os
import sys
import unittest
from unittest.mock import patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")
DESIGNER_SCRIPT = os.path.join(SCRIPTS_DIR, "designer.py")

if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import designer


class TestDesignerRouting(unittest.TestCase):
    """Verifies Designer routes through fleet.query_fleet instead of LiteLLM."""

    def test_no_hardcoded_litellm_proxy_or_fleet_default(self):
        with open(DESIGNER_SCRIPT, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertNotIn("localhost:4000", content)
        self.assertNotIn("designer-fleet", content)
        self.assertNotIn("urllib.request", content)

    def test_model_default_empty(self):
        self.assertEqual(designer.MODEL, os.getenv("DESIGNER_MODEL", ""))

    @patch("designer.record_telemetry")
    @patch("designer.get_last_usage", return_value={"model": "test-model", "tokens_in": 10, "tokens_out": 5})
    @patch("designer.query_fleet", return_value="UX review result")
    @patch("designer.get_design_intelligence", return_value="")
    def test_run_ux_review_uses_query_fleet_designer_role(
        self, mock_intel, mock_query, mock_usage, mock_telemetry
    ):
        result = designer.run_ux_review(REPO_ROOT)

        self.assertEqual(result, "UX review result")
        mock_query.assert_called_once()
        args, kwargs = mock_query.call_args
        self.assertIn("You are Designer", args[0])
        self.assertEqual(kwargs.get("role"), "designer")
        self.assertEqual(kwargs.get("model_hint"), designer.MODEL)
        self.assertEqual(kwargs.get("title"), "AMASE: Designer")
        self.assertIn("system_prompt", kwargs)
        mock_telemetry.assert_called_once()

    @patch("designer.record_telemetry")
    @patch("designer.get_last_usage", return_value={})
    @patch("designer.query_fleet", side_effect=RuntimeError("Fleet unavailable"))
    @patch("designer.get_design_intelligence", return_value="")
    def test_run_ux_review_handles_fleet_failure(
        self, mock_intel, mock_query, mock_usage, mock_telemetry
    ):
        result = designer.run_ux_review(REPO_ROOT)

        self.assertIsNone(result)
        mock_query.assert_called_once()
        mock_telemetry.assert_not_called()


if __name__ == "__main__":
    unittest.main()
