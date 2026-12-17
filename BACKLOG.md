- [ ] **TASK-ENG-9F6C59DA: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-998': All worker fleet models failed without producing a valid git commit for TASK-998
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh passes.

- [ ] **TASK-190: Add Unit Tests for Telemetry and `amase stats` Formatting Helpers**
  - **Goal:** Create `tests/test_stats.py` covering `format_duration` boundaries (seconds/minutes/hours), `format_table_rows` field formatting and commit truncation, `compute_role_summary` aggregation, and `print_tables` empty/role ordering behavior so `amase stats` formatting is regression-protected. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/stats.py:16`, `scripts/stats.py:30`, `scripts/stats.py:51`, `amase:242`)
  - **Files:** `tests/test_stats.py`
  - **Criteria:** `python3 -m unittest tests/test_stats.py && .amase/test-gate.sh` exits 0.
