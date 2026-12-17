"""Unit tests for Researcher Persona Runner telemetry call (TASK-186)."""

import inspect
import os
import sys
import unittest
from unittest.mock import patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")

if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import research
import telemetry

FAKE_CONTEXT = {
    "repo_dir": REPO_ROOT,
    "query": "auth",
    "tracked_files": ["scripts/research.py"],
    "manifests": [],
    "scope": "",
    "recent_commits": [],
}


class TestResearchTelemetry(unittest.TestCase):
    """Verifies run_research calls telemetry.record with its real signature."""

    @patch("research.record_telemetry")
    @patch(
        "research.get_last_usage",
        return_value={"model": "test-model", "tokens_in": 12, "tokens_out": 7},
    )
    @patch("research.query_fleet", return_value="# Research Brief")
    @patch("research.collect_research_context", return_value=FAKE_CONTEXT)
    def test_run_research_records_telemetry_matching_record_signature(
        self, _mock_ctx, mock_query, _mock_usage, mock_telemetry
    ):
        result = research.run_research(REPO_ROOT, "auth")

        self.assertEqual(result, "# Research Brief")
        mock_query.assert_called_once()
        self.assertEqual(mock_query.call_args.kwargs.get("role"), "researcher")
        mock_telemetry.assert_called_once()

        # The recorded call must bind cleanly to telemetry.record's signature.
        bound_args, bound_kwargs = mock_telemetry.call_args
        inspect.signature(telemetry.record).bind(*bound_args, **bound_kwargs)

        args, kwargs = mock_telemetry.call_args
        self.assertEqual(args, (os.path.abspath(REPO_ROOT),))
        self.assertEqual(kwargs["task_id"], "RESEARCH")
        self.assertEqual(kwargs["role"], "researcher")
        self.assertEqual(kwargs["model"], "test-model")
        self.assertIsInstance(kwargs["duration_seconds"], int)
        self.assertEqual(kwargs["tokens_in"], 12)
        self.assertEqual(kwargs["tokens_out"], 7)
        self.assertEqual(kwargs["status"], "researched")

    @patch("research.record_telemetry", side_effect=OSError("disk full"))
    @patch("research.get_last_usage", return_value={})
    @patch("research.query_fleet", return_value="# Research Brief")
    @patch("research.collect_research_context", return_value=FAKE_CONTEXT)
    def test_telemetry_failure_keeps_fleet_result(
        self, _mock_ctx, mock_query, _mock_usage, mock_telemetry
    ):
        result = research.run_research(REPO_ROOT, "auth")

        self.assertEqual(result, "# Research Brief")
        mock_telemetry.assert_called_once()

    @patch("research.record_telemetry")
    @patch("research.get_last_usage", return_value={})
    @patch("research.query_fleet", side_effect=RuntimeError("Fleet unavailable"))
    @patch("research.collect_research_context", return_value=FAKE_CONTEXT)
    def test_fleet_failure_records_no_telemetry_and_falls_back(
        self, _mock_ctx, mock_query, _mock_usage, mock_telemetry
    ):
        result = research.run_research(REPO_ROOT, "auth")

        self.assertIn("# Research Brief: auth", result)
        mock_query.assert_called_once()
        mock_telemetry.assert_not_called()


if __name__ == "__main__":
    unittest.main()
