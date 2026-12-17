	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [x] **TASK-185: Add Unit Tests for Token Extraction and Telemetry Backfill**
  - **Goal:** Cover `scripts/extract_tokens.py` DB matching, log/duration fallback heuristics, and zero-token telemetry backfill with deterministic temporary SQLite/worktree fixtures so token metrics cannot silently regress (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/extract_tokens.py:26`, `scripts/extract_tokens.py:143`, `scripts/extract_tokens.py:156`)
  - **Files:** tests/test_extract_tokens.py, scripts/extract_tokens.py
  - **Criteria:** `python3 -m unittest tests.test_extract_tokens && .amase/test-gate.sh` exits 0, with tests covering DB task-id/worktree/time-window matches, `.amase-worker.log` size fallback, duration fallback, and `backfill_telemetry` updating only zero-token rows without requiring a live OpenCode database

- [ ] **TASK-ENG-9F6C59DA: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-01': All worker fleet models failed without producing a valid git commit for TASK-01
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh passes.
