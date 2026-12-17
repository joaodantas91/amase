import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import stats
import telemetry


class TestFormatDuration(unittest.TestCase):
    def test_seconds_boundaries(self):
        self.assertEqual(stats.format_duration(0), "0s")
        self.assertEqual(stats.format_duration(1), "1s")
        self.assertEqual(stats.format_duration(59), "59s")

    def test_minutes_boundaries(self):
        self.assertEqual(stats.format_duration(60), "1m 0s")
        self.assertEqual(stats.format_duration(61), "1m 1s")
        self.assertEqual(stats.format_duration(3599), "59m 59s")

    def test_hours_boundaries(self):
        self.assertEqual(stats.format_duration(3600), "1h 0m")
        self.assertEqual(stats.format_duration(3661), "1h 1m")
        self.assertEqual(stats.format_duration(7322), "2h 2m")

    def test_float_and_string_inputs_coerced_to_int(self):
        self.assertEqual(stats.format_duration(61.9), "1m 1s")
        self.assertEqual(stats.format_duration("120"), "2m 0s")


class TestFormatTableRows(unittest.TestCase):
    def test_full_entry_formatting(self):
        entries = [
            {
                "timestamp": "2026-12-17T14:08:11.123456-03:00",
                "role": "sentinel",
                "task_id": "TASK-190",
                "model": "provider/model",
                "duration_seconds": 125,
                "tokens_in": 1234,
                "tokens_out": 5678,
                "commit_hash": "abcdef1234567890",
                "cost_usd": 0.42,
            }
        ]
        rows = stats.format_table_rows(entries)
        self.assertEqual(
            rows,
            [
                (
                    "2026-12-17T14:08:11",
                    "sentinel",
                    "TASK-190",
                    "provider/model",
                    "1,234 / 5,678",
                    125,
                    "abcdef12",
                    0.42,
                )
            ],
        )

    def test_commit_hash_truncated_to_eight_chars(self):
        entries = [{"commit_hash": "0123456789abcdef"}]
        rows = stats.format_table_rows(entries)
        self.assertEqual(rows[0][6], "01234567")

    def test_short_commit_hash_preserved(self):
        entries = [{"commit_hash": "abc123"}]
        rows = stats.format_table_rows(entries)
        self.assertEqual(rows[0][6], "abc123")

    def test_defaults_for_missing_fields(self):
        entries = [{}]
        rows = stats.format_table_rows(entries)
        self.assertEqual(rows, [("N/A", "builder", "N/A", "N/A", "N/A", 0, "", 0.0)])

    def test_zero_tokens_renders_na(self):
        entries = [{"tokens_in": 0, "tokens_out": 0}]
        rows = stats.format_table_rows(entries)
        self.assertEqual(rows[0][4], "N/A")

    def test_only_one_token_side_present_renders_pair(self):
        entries = [{"tokens_in": 1000, "tokens_out": 0}]
        rows = stats.format_table_rows(entries)
        self.assertEqual(rows[0][4], "1,000 / 0")


class TestComputeRoleSummary(unittest.TestCase):
    def test_aggregates_multiple_entries_per_role(self):
        entries = [
            {
                "role": "builder",
                "tokens_in": 100,
                "tokens_out": 50,
                "duration_seconds": 30,
                "cost_usd": 0.10,
            },
            {
                "role": "builder",
                "tokens_in": 200,
                "tokens_out": 75,
                "duration_seconds": 45,
                "cost_usd": 0.25,
            },
            {
                "role": "scout",
                "tokens_in": 10,
                "tokens_out": 5,
                "duration_seconds": 5,
                "cost_usd": 0.01,
            },
        ]
        summary = stats.compute_role_summary(entries)
        self.assertEqual(
            summary["builder"],
            {
                "runs": 2,
                "tokens_in": 300,
                "tokens_out": 125,
                "duration": 75,
                "cost": 0.35,
            },
        )
        self.assertEqual(
            summary["scout"],
            {
                "runs": 1,
                "tokens_in": 10,
                "tokens_out": 5,
                "duration": 5,
                "cost": 0.01,
            },
        )

    def test_defaults_missing_role_and_metrics(self):
        summary = stats.compute_role_summary([{}])
        self.assertEqual(
            summary,
            {
                "builder": {
                    "runs": 1,
                    "tokens_in": 0,
                    "tokens_out": 0,
                    "duration": 0,
                    "cost": 0.0,
                }
            },
        )

    def test_empty_entries(self):
        self.assertEqual(stats.compute_role_summary([]), {})


class TestPrintTables(unittest.TestCase):
    def _capture(self, rows, roles_summary):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            stats.print_tables(rows, roles_summary)
        return buf.getvalue()

    def test_empty_rows_prints_hint_and_returns(self):
        out = self._capture([], {})
        self.assertIn("No telemetry entries found.", out)
        self.assertIn("amase init", out)
        self.assertNotIn("TIMESTAMP", out)
        self.assertNotIn("ROLE BREAKDOWN", out)

    def test_role_ordering_builder_sentinel_scout_others(self):
        roles_summary = {
            "custom": {
                "runs": 1,
                "tokens_in": 1,
                "tokens_out": 1,
                "duration": 1,
                "cost": 0.01,
            },
            "scout": {
                "runs": 1,
                "tokens_in": 2,
                "tokens_out": 2,
                "duration": 2,
                "cost": 0.02,
            },
            "sentinel": {
                "runs": 1,
                "tokens_in": 3,
                "tokens_out": 3,
                "duration": 3,
                "cost": 0.03,
            },
            "builder": {
                "runs": 1,
                "tokens_in": 4,
                "tokens_out": 4,
                "duration": 4,
                "cost": 0.04,
            },
        }
        rows = [("2026-12-17T14:08:11", "builder", "TASK-1", "model", "4 / 4", 4, "", 0.04)]
        out = self._capture(rows, roles_summary)
        role_lines = [
            line for line in out.splitlines()
            if line.startswith("| ") and any(
                name in line for name in ("Builder", "Sentinel", "Scout", "Custom")
            )
        ]
        self.assertEqual(len(role_lines), 4)
        self.assertIn("Builder", role_lines[0])
        self.assertIn("Sentinel", role_lines[1])
        self.assertIn("Scout", role_lines[2])
        self.assertIn("Custom", role_lines[3])

    def test_prints_activity_row_and_totals(self):
        rows = [
            (
                "2026-12-17T14:08:11",
                "builder",
                "TASK-190",
                "provider/model",
                "1,000 / 500",
                125,
                "abcdef12",
                1.5,
            )
        ]
        roles_summary = stats.compute_role_summary(
            [
                {
                    "role": "builder",
                    "tokens_in": 1000,
                    "tokens_out": 500,
                    "duration_seconds": 125,
                    "cost_usd": 1.5,
                }
            ]
        )
        out = self._capture(rows, roles_summary)
        self.assertIn("TIMESTAMP", out)
        self.assertIn("ROLE", out)
        self.assertIn("2m 5s", out)
        self.assertIn("$1.50", out)
        self.assertIn("TASK-190", out)
        self.assertIn("1,500", out)
        self.assertIn("TOTAL", out)


class TestTelemetryRecord(unittest.TestCase):
    def test_record_appends_entry_with_truncated_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            telemetry.record(
                tmp,
                "TASK-190",
                role="builder",
                model="provider/model",
                duration_seconds=42,
                tokens_in=10,
                tokens_out=20,
                commit_hash="0123456789abcdef",
                cost_usd=0.5,
            )
            path = os.path.join(tmp, ".amase", "telemetry.jsonl")
            with open(path) as f:
                entry = json.loads(f.readline())
            self.assertEqual(entry["task_id"], "TASK-190")
            self.assertEqual(entry["role"], "builder")
            self.assertEqual(entry["model"], "provider/model")
            self.assertEqual(entry["duration_seconds"], 42)
            self.assertEqual(entry["tokens_in"], 10)
            self.assertEqual(entry["tokens_out"], 20)
            self.assertEqual(entry["commit_hash"], "0123456789ab")
            self.assertEqual(entry["cost_usd"], 0.5)
            self.assertIn("timestamp", entry)


if __name__ == "__main__":
    unittest.main()
