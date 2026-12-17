- [ ] **TASK-192: Sync stale test-wiring pre-commit hook with hardened guards and fix premature exit**
  - **Goal:** Replace the embedded hook in `scripts/test-wiring.sh` with the hardened added-line type-bypass and Red Zone (including `.env*` and deletions) logic used by dispatch/run-task and remove the stray heredoc `exit 0` so `chmod +x` and simulator verification steps actually run. (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/test-wiring.sh:106`, `scripts/test-wiring.sh:116`, `scripts/test-wiring.sh:119`, `scripts/test-wiring.sh:127`, `scripts/dispatch-worker.sh:214`)
  - **Files:** `scripts/test-wiring.sh`, `tests/test_precommit_hook.py`
  - **Criteria:** `bash -n scripts/test-wiring.sh && python3 -m unittest tests.test_precommit_hook && .amase/test-gate.sh` exits 0.

- [ ] **TASK-ENG-9F6C59DA: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-998': All worker fleet models failed without producing a valid git commit for TASK-998
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh passes.
