	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-182: Align token_audit Pruning With prune-prompt nocompress Preservation**
  - **Goal:** Make `scripts/token_audit.py` reuse or match `scripts/prune-prompt.py` behavior so `<!-- nocompress -->` blocks are preserved during savings estimates instead of being falsely counted as pruned savings (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/token_audit.py:31`, `scripts/prune-prompt.py:5`, `scripts/prune-prompt.py:29`)
  - **Files:** scripts/token_audit.py, tests/test_token_audit.py
  - **Criteria:** `python3 -m unittest tests.test_token_audit && python3 scripts/token_audit.py --strict && .amase/test-gate.sh` exits 0, with a test asserting a `<!-- nocompress -->...<!-- /nocompress -->` block is preserved unchanged and contributes zero pruning savings

- [ ] **TASK-183: Enforce Prompt 3KB Token Budget in Self-Test Gate**
  - **Goal:** Run `scripts/token_audit.py --strict` from `.amase/test-gate.sh` so persona and prompt files exceeding the 3KB scope boundary fail the gate deterministically (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `.amase/test-gate.sh:35`, `scripts/token_audit.py:226`, `.amase/scope.md` "Prompt Specifications ... must stay under 3KB per file")
  - **Files:** .amase/test-gate.sh, tests/test_prompt_budget_gate.py
  - **Criteria:** `python3 -m unittest tests.test_prompt_budget_gate && .amase/test-gate.sh` exits 0, with a test proving the gate invokes `token_audit.py --strict` and exits non-zero when a prompt file exceeds `--max-bytes`
- [ ] **TASK-184: Fix Worker Runner Pipeline PID/Exit Status Capture in dispatch-worker.sh**
  - **Goal:** Stop `dispatch-worker.sh` from recording the pipeline tail (`tee`/`stream_filter.py`) as `WORKER_PID`, so timeout/runner exit codes are preserved (e.g., `124` classified as `timeout`), watchdog stops kill the real worker process, and `FLEET_EXHAUSTED` incidents reflect actual model failures instead of misattributed pipeline exits (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/dispatch-worker.sh:322`, `scripts/dispatch-worker.sh:328`, `scripts/dispatch-worker.sh:336`, `scripts/dispatch-worker.sh:389`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_dispatch_worker.py
  - **Criteria:** `python3 -m unittest tests.test_dispatch_worker tests.test_dispatch_failover && bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh` exits 0, with a test proving the generated runner captures the timeout/runner exit status (including `124` → `timeout`) and never treats `tee`/`stream_filter.py` as the killed worker PID
- [ ] **TASK-185: Add Unit Tests for Token Extraction and Telemetry Backfill**
  - **Goal:** Cover `scripts/extract_tokens.py` DB matching, log/duration fallback heuristics, and zero-token telemetry backfill with deterministic temporary SQLite/worktree fixtures so token metrics cannot silently regress (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/extract_tokens.py:26`, `scripts/extract_tokens.py:143`, `scripts/extract_tokens.py:156`)
  - **Files:** tests/test_extract_tokens.py, scripts/extract_tokens.py
  - **Criteria:** `python3 -m unittest tests.test_extract_tokens && .amase/test-gate.sh` exits 0, with tests covering DB task-id/worktree/time-window matches, `.amase-worker.log` size fallback, duration fallback, and `backfill_telemetry` updating only zero-token rows without requiring a live OpenCode database
- [ ] **TASK-ENG-9F6C59DA: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-01': All worker fleet models failed without producing a valid git commit for TASK-01
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh passes.
