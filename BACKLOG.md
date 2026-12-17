	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-189: Align Legacy `run-task.sh` Worktree Pre-Commit Hook With Red-Zone and Type-Bypass Guard**
  - **Goal:** Update the inline pre-commit hook injected by `scripts/run-task.sh` to block `.env`/`.env.*` files and type bypasses (`as any`, `@ts-ignore`) in the same added-line-only, Svelte-inclusive way as `scripts/dispatch-worker.sh`, and add a regression test verifying the legacy hook blocks forbidden files and bypasses. (`Priority`: `P2`, `Confidence`: `MEDIUM`, `Evidence`: `scripts/run-task.sh:414`, `scripts/run-task.sh:429`, `scripts/dispatch-worker.sh:192`)
  - **Files:** `scripts/run-task.sh`, `tests/test_run_task.py`
  - **Criteria:** `python3 -m unittest tests/test_run_task.py && bash -n scripts/run-task.sh && .amase/test-gate.sh` exits 0.

- [ ] **TASK-ENG-9F6C59DA: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-998': All worker fleet models failed without producing a valid git commit for TASK-998
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh passes.
- [ ] **TASK-190: Add Unit Tests for Telemetry and `amase stats` Formatting Helpers**
  - **Goal:** Create `tests/test_stats.py` covering `format_duration` boundaries (seconds/minutes/hours), `format_table_rows` field formatting and commit truncation, `compute_role_summary` aggregation, and `print_tables` empty/role ordering behavior so `amase stats` formatting is regression-protected. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/stats.py:16`, `scripts/stats.py:30`, `scripts/stats.py:51`, `amase:242`)
  - **Files:** `tests/test_stats.py`
  - **Criteria:** `python3 -m unittest tests/test_stats.py && .amase/test-gate.sh` exits 0.
