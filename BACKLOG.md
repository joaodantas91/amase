	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-173: Goal-Traceable PM Tasks With Dependencies**
  - **Goal:** Extend PM task output and validation with backward-compatible Traces and Depends fields and an optional one-line Decision field for important accepted decisions so each task is goal-traceable and sequencing is explicit after TASK-172.
  - **Files:** scripts/pm.py, tests/test_pm.py
  - **Criteria:** python3 -m unittest tests.test_pm && python3 -m py_compile scripts/pm.py

- [ ] **TASK-174: Stop Scout Auto-Adding Speculative Backlog Tasks**
  - **Goal:** Remove the autonomous lookahead pipeline in amase that appends Scout sanitize output directly to BACKLOG.md so speculative findings reach the backlog only through explicit reviewed amase scout --apply queuing.
  - **Files:** amase, tests/test_amase_cli.py
  - **Criteria:** bash -n amase && python3 -m unittest tests.test_amase_cli tests.test_scout
- [ ] **TASK-176: Resolve FLEET_EXHAUSTED Stale-Log Failover Cascade in dispatch-worker.sh**
  - **Goal:** Scope the quota/SQLite sub-watchdog greps in the generated worker runner to `LOG_FILE` bytes appended since the current model started (per-model offset, mirroring the global-log offset) so a previous model's quota error cannot instantly kill every subsequent fleet model and spuriously record `FLEET_EXHAUSTED` (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/dispatch-worker.sh:258`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_dispatch_failover.py
  - **Criteria:** `bash -n scripts/dispatch-worker.sh && python3 -m unittest tests.test_dispatch_failover && .amase/test-gate.sh` exits 0, with tests proving a pre-seeded quota line does not trigger failover but a newly appended one does
- [ ] **TASK-177: Route Designer Persona Through Policy-R-routed query_fleet**
  - **Goal:** Replace `scripts/designer.py`'s hardcoded LiteLLM localhost urllib call and `designer-fleet` default with `fleet.query_fleet(role="designer")` mirroring sentinel/scout so designer honours `.amase/config.json` `persona_routing` and the `DESIGNER_MODEL` hint instead of bypassing the model registry (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/designer.py:14`)
  - **Files:** scripts/designer.py, tests/test_designer.py
  - **Criteria:** `python3 -m py_compile scripts/designer.py && python3 -m unittest tests.test_designer && ! grep -q "localhost:4000" scripts/designer.py` exits 0
