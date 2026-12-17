	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-ENG-9F6C59DA: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-01': All worker fleet models failed without producing a valid git commit for TASK-01
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh passes.
- [ ] **TASK-186: Fix Researcher Telemetry Record Call to Match telemetry.record Signature**
  - **Goal:** Pass arguments to `record_telemetry` in `scripts/research.py` using the actual `telemetry.record(repo_dir, task_id, role, model, duration_seconds, tokens_in, tokens_out, ...)` signature so live fleet research results are not silently discarded by the broad `except` fallback, and add regression coverage proving a live result is returned and telemetry is written. (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/research.py:160`, `scripts/telemetry.py:12`)
  - **Files:** `scripts/research.py`, `tests/test_research.py`
  - **Criteria:** `python3 -m unittest tests/test_research.py && .amase/test-gate.sh` exits 0.
- [ ] **TASK-187: Add Unit Tests Covering Parallel Dispatcher Task Parsing, Conflict Batching, and Dry-Run Planning**
  - **Goal:** Create focused unittest coverage for `scripts/parallel_dispatcher.py` covering `parse_pending_tasks` extraction of task IDs/titles/files/goals, conflict-safe batching in `compute_non_conflicting_batches`, and `--dry-run` exit/output so the untested parallel execution planner cannot regress silently. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/parallel_dispatcher.py:51`, `scripts/parallel_dispatcher.py:106`, `scripts/parallel_dispatcher.py:116`, `scripts/parallel_dispatcher.py:177`)
  - **Files:** `tests/test_parallel_dispatcher.py`, `scripts/parallel_dispatcher.py`
  - **Criteria:** `python3 -m unittest tests/test_parallel_dispatcher.py && .amase/test-gate.sh` exits 0.
