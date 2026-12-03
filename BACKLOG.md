# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-01: Update sentinel.py to emit audit table to AUDIT.md and route TASK-SEC-* items to BACKLOG.md**
  - **Goal:** Modify (or create) `scripts/sentinel.py` so that it writes only the audit table section to `AUDIT.md` and appends any lines matching the pattern `TASK-SEC-*` to `BACKLOG.md`.
  - **Files:** `scripts/sentinel.py`
  - **Criteria:** Run the command  
