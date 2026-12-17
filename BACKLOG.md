- [ ] **TASK-190: Add Unit Tests for Telemetry and `amase stats` Formatting Helpers**
  - **Goal:** Create `tests/test_stats.py` covering `format_duration` boundaries (seconds/minutes/hours), `format_table_rows` field formatting and commit truncation, `compute_role_summary` aggregation, and `print_tables` empty/role ordering behavior so `amase stats` formatting is regression-protected. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/stats.py:16`, `scripts/stats.py:30`, `scripts/stats.py:51`, `amase:242`)
  - **Files:** `tests/test_stats.py`
  - **Criteria:** `python3 -m unittest tests/test_stats.py && .amase/test-gate.sh` exits 0.

- [ ] **TASK-192: Sync stale test-wiring pre-commit hook with hardened guards and fix premature exit**
  - **Goal:** Replace the embedded hook in `scripts/test-wiring.sh` with the hardened added-line type-bypass and Red Zone (including `.env*` and deletions) logic used by dispatch/run-task and remove the stray heredoc `exit 0` so `chmod +x` and simulator verification steps actually run. (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/test-wiring.sh:106`, `scripts/test-wiring.sh:116`, `scripts/test-wiring.sh:119`, `scripts/test-wiring.sh:127`, `scripts/dispatch-worker.sh:214`)
  - **Files:** `scripts/test-wiring.sh`, `tests/test_precommit_hook.py`
  - **Criteria:** `bash -n scripts/test-wiring.sh && python3 -m unittest tests.test_precommit_hook && .amase/test-gate.sh` exits 0.
