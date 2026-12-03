# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-01: Add `scripts/settle-task.sh` to enforce per‑task Criteria**
  - **Goal:** Implement a Bash helper that, given a task ID, extracts the `Criteria:` command from `BACKLOG.md`, runs it, and exits with the command’s status so settlement is rejected on failure.
  - **Files:** `scripts/settle-task.sh`
  - **Criteria:** `bash scripts/settle-task.sh TASK-01 && echo "OK"` exits with code 0 (passes when the Criteria command succeeds).

- [ ] **TASK-02: Add verification test for `settle-task.sh`**
  - **Goal:** Provide a deterministic test that creates a temporary BACKLOG entry with a known passing and failing Criteria, runs `settle-task.sh` for each, and confirms the script returns 0 for success and non‑zero for failure.
  - **Files:** `scripts/test_settle_task.sh`
  - **Criteria:** `bash .amase/test-gate.sh` exits with code 0 (the test script runs and reports success).
