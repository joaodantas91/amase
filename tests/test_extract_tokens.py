"""Unit tests for extract_tokens.py (TASK-185).

Covers DB task-id/worktree/time-window matching, log-size and duration
fallback heuristics, and zero-token telemetry backfill, using deterministic
temporary SQLite/worktree fixtures (no live OpenCode database required).
"""

import json
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import extract_tokens  # noqa: E402


def _create_db(path: str, sessions: list[tuple[str, int, int, int]]):
    """Create a fixture opencode.db schema with (directory, tin, tout, created_ms) rows."""
    con = sqlite3.connect(path)
    con.execute(
        """
        CREATE TABLE session (
            directory TEXT,
            tokens_input INTEGER,
            tokens_output INTEGER,
            time_created INTEGER
        )
        """
    )
    con.executemany(
        "INSERT INTO session (directory, tokens_input, tokens_output, time_created)"
        " VALUES (?, ?, ?, ?)",
        sessions,
    )
    con.commit()
    con.close()


class _TempDirsMixin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo_dir = os.path.join(self.tmp.name, "repo")
        self.worktree = os.path.join(self.tmp.name, "wt")
        os.makedirs(self.repo_dir, exist_ok=True)
        os.makedirs(self.worktree, exist_ok=True)

    def _db(self, sessions):
        db_path = os.path.join(self.tmp.name, "opencode.db")
        _create_db(db_path, sessions)
        return db_path


class TestDbMatching(_TempDirsMixin):
    """extract_tokens_from_db must match task_id, worktree path, and time window."""

    def test_no_db_returns_no_db(self):
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=""):
            result = extract_tokens.extract_tokens_from_db(self.repo_dir, "TASK-1")
        self.assertEqual(result, (0, 0, "no_db"))

    def test_task_id_match(self):
        db = self._db([("/x/.worktrees/TASK-185", 500, 200, 1000)])
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=db):
            tin, tout, source = extract_tokens.extract_tokens_from_db(
                self.repo_dir, "TASK-185"
            )
        self.assertEqual((tin, tout, source), (500, 200, "db_task_id"))

    def test_task_id_prefers_most_recent(self):
        db = self._db(
            [
                ("/x/.worktrees/TASK-185", 100, 10, 1000),
                ("/x/.worktrees/TASK-185-old", 700, 300, 2000),
            ]
        )
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=db):
            tin, tout, source = extract_tokens.extract_tokens_from_db(
                self.repo_dir, "TASK-185"
            )
        self.assertEqual((tin, tout, source), (700, 300, "db_task_id"))

    def test_worktree_exact_match(self):
        db = self._db([(self.worktree, 900, 400, 1000)])
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=db):
            tin, tout, source = extract_tokens.extract_tokens_from_db(
                self.repo_dir, "", worktree_path=self.worktree
            )
        self.assertEqual((tin, tout, source), (900, 400, "db_worktree"))

    def test_time_window_sums_rows(self):
        db = self._db(
            [
                (self.repo_dir, 100, 50, 1_000),
                (os.path.join(self.repo_dir, "sub"), 200, 100, 2_000),
                (self.repo_dir, 300, 150, 500),  # before window start
            ]
        )
        start = 31  # seconds; window start_ms = 31000 - 30000 = 1000
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=db):
            tin, tout, source = extract_tokens.extract_tokens_from_db(
                self.repo_dir, "", start_time=start
            )
        self.assertEqual(source, "db_time_window")
        self.assertEqual((tin, tout), (300, 150))


    def test_empty_db_returns_not_found(self):
        db = self._db([])
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=db):
            tin, tout, source = extract_tokens.extract_tokens_from_db(
                self.repo_dir, "TASK-185"
            )
        self.assertEqual((tin, tout, source), (0, 0, "not_found"))

    def test_corrupt_db_returns_not_found(self):
        db_path = os.path.join(self.tmp.name, "corrupt.db")
        with open(db_path, "w") as f:
            f.write("not a sqlite database")
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=db_path):
            tin, tout, source = extract_tokens.extract_tokens_from_db(
                self.repo_dir, "TASK-185"
            )
        self.assertEqual((tin, tout, source), (0, 0, "not_found"))


class TestFallbackHeuristics(_TempDirsMixin):
    """estimate_fallback_tokens must use log size, then duration."""

    def test_worker_log_size_fallback(self):
        log_path = os.path.join(self.worktree, ".amase-worker.log")
        with open(log_path, "wb") as f:
            f.write(b"x" * 40_000)  # 40k bytes -> in 10000, out 2000
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=""):
            tin, tout, source = extract_tokens.estimate_fallback_tokens(
                self.repo_dir, self.worktree
            )
        self.assertEqual(source, "heuristic_log_size")
        self.assertEqual((tin, tout), (10_000, 2_000))

    def test_small_log_hits_floors(self):
        log_path = os.path.join(self.worktree, ".amase-worker.log")
        with open(log_path, "wb") as f:
            f.write(b"x" * 1_000)
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=""):
            tin, tout, source = extract_tokens.estimate_fallback_tokens(
                self.repo_dir, self.worktree
            )
        self.assertEqual(source, "heuristic_log_size")
        self.assertEqual((tin, tout), (2_500, 400))

    def test_duration_fallback(self):
        # No log; non-git repo -> diff fails -> tokens_out base 450.
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=""):
            tin, tout, source = extract_tokens.estimate_fallback_tokens(
                self.repo_dir, "", duration_seconds=120
            )
        self.assertEqual(source, "heuristic_duration")
        self.assertEqual((tin, tout), (6_700, 680))  # 120*35+2500 / 120*4+200 vs 450

    def test_extract_tokens_prefers_db_over_log(self):
        log_path = os.path.join(self.worktree, ".amase-worker.log")
        with open(log_path, "wb") as f:
            f.write(b"x" * 40_000)
        db = self._db([(self.worktree, 111, 222, 1000)])
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=db):
            tin, tout, source = extract_tokens.extract_tokens(
                self.repo_dir, worktree_path=self.worktree
            )
        self.assertEqual(source, "db_worktree")
        self.assertEqual((tin, tout), (111, 222))

    def test_extract_tokens_falls_back_to_log_without_db(self):
        log_path = os.path.join(self.worktree, ".amase-worker.log")
        with open(log_path, "wb") as f:
            f.write(b"x" * 40_000)
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=""):
            tin, tout, source = extract_tokens.extract_tokens(
                self.repo_dir, worktree_path=self.worktree
            )
        self.assertEqual(source, "heuristic_log_size")
        self.assertEqual((tin, tout), (10_000, 2_000))


class TestBackfillTelemetry(_TempDirsMixin):
    """backfill_telemetry must update only zero-token rows, no live DB needed."""

    def _write_telemetry(self, entries):
        amase_dir = os.path.join(self.repo_dir, ".amase")
        os.makedirs(amase_dir, exist_ok=True)
        telem_path = os.path.join(amase_dir, "telemetry.jsonl")
        with open(telem_path, "w") as f:
            for e in entries:
                f.write(json.dumps(e) + "\n")
        return telem_path

    def test_backfills_zero_token_rows_via_duration_heuristic(self):
        self._write_telemetry(
            [
                {
                    "task_id": "TASK-185",
                    "role": "builder",
                    "timestamp": "2026-12-17T12:00:00",
                    "duration_seconds": 100,
                    "tokens_in": 0,
                    "tokens_out": 0,
                }
            ]
        )
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=""):
            count = extract_tokens.backfill_telemetry(self.repo_dir)
        self.assertEqual(count, 1)
        with open(os.path.join(self.repo_dir, ".amase", "telemetry.jsonl")) as f:
            entry = json.loads(f.readline())
        self.assertEqual(entry["tokens_in"], 6_000)  # 100*35 + 2500
        self.assertEqual(entry["tokens_out"], 600)  # 100*4 + 200
        self.assertEqual(entry["role"], "builder")
        self.assertEqual(entry["task_id"], "TASK-185")

    def test_backfills_missing_tokens_keys(self):
        self._write_telemetry(
            [{"task_id": "TASK-9", "duration_seconds": 0, "timestamp": ""}]
        )
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=""):
            count = extract_tokens.backfill_telemetry(self.repo_dir)
        self.assertEqual(count, 1)
        with open(os.path.join(self.repo_dir, ".amase", "telemetry.jsonl")) as f:
            entry = json.loads(f.readline())
        self.assertEqual(entry["tokens_in"], 3_500)  # max(3500, 450*6)
        self.assertEqual(entry["tokens_out"], 450)  # non-git diff failure floor

    def test_skips_already_populated_rows(self):
        populated = {
            "task_id": "TASK-1",
            "role": "scout",
            "tokens_in": 1234,
            "tokens_out": 567,
        }
        self._write_telemetry([populated])
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=""):
            count = extract_tokens.backfill_telemetry(self.repo_dir)
        self.assertEqual(count, 0)
        with open(os.path.join(self.repo_dir, ".amase", "telemetry.jsonl")) as f:
            entry = json.loads(f.readline())
        self.assertEqual(entry, populated)

    def test_mixed_rows_backfills_only_zero_tokens(self):
        zero = {"task_id": "TASK-2", "duration_seconds": 100, "timestamp": ""}
        good = {"task_id": "TASK-3", "tokens_in": 9, "tokens_out": 8}
        self._write_telemetry([zero, good])
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=""):
            count = extract_tokens.backfill_telemetry(self.repo_dir)
        self.assertEqual(count, 1)
        with open(os.path.join(self.repo_dir, ".amase", "telemetry.jsonl")) as f:
            first, second = (json.loads(line) for line in f if line.strip())
        self.assertEqual(first["tokens_in"], 6_000)
        self.assertEqual(first["tokens_out"], 600)
        self.assertEqual((second["tokens_in"], second["tokens_out"]), (9, 8))

    def test_skips_corrupt_lines(self):
        amase_dir = os.path.join(self.repo_dir, ".amase")
        os.makedirs(amase_dir, exist_ok=True)
        telem_path = os.path.join(amase_dir, "telemetry.jsonl")
        good = {"task_id": "TASK-4", "duration_seconds": 100, "timestamp": ""}
        with open(telem_path, "w") as f:
            f.write("{not json}\n")
            f.write("\n")
            f.write(json.dumps(good) + "\n")
        with mock.patch.object(extract_tokens, "get_opencode_db_path", return_value=""):
            count = extract_tokens.backfill_telemetry(self.repo_dir)
        self.assertEqual(count, 1)
        with open(telem_path) as f:
            lines = [json.loads(line) for line in f if line.strip()]
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["tokens_in"], 6_000)

    def test_missing_telemetry_file_returns_zero(self):
        self.assertEqual(extract_tokens.backfill_telemetry(self.repo_dir), 0)


class TestCliOutput(unittest.TestCase):
    def test_main_json_output(self):
        from io import StringIO

        with mock.patch.object(
            extract_tokens, "get_opencode_db_path", return_value=""
        ), mock.patch.object(
            sys, "stdout", new=StringIO()
        ) as fake_out, mock.patch.object(
            sys, "argv", ["extract_tokens.py", "--json", "--duration", "0"]
        ):
            extract_tokens.main()
        result = json.loads(fake_out.getvalue())
        self.assertEqual(result["source"], "heuristic_duration")
        self.assertGreater(result["tokens_in"], 0)
        self.assertGreater(result["tokens_out"], 0)


if __name__ == "__main__":
    unittest.main()
