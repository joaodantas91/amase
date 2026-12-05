# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-136: Isolate failure tests to tempdir**
  - **Goal:** Isolate failure artifact tests to a temporary directory in `tests/test_run_task.py` so test runs do not write to `.amase/failures/`.
  - **Files:** `tests/test_run_task.py`
  - **Criteria:** `python3 -m unittest tests/test_run_task.py`

- [ ] **TASK-137: Reject .amase/failures commits in settle-task**
  - **Goal:** Update the diff audit in `scripts/settle-task.sh` to reject any `.amase/failures/` path as a forbidden runtime artifact and add unit test coverage in `tests/test_settle_task.py`.
  - **Files:** `scripts/settle-task.sh`, `tests/test_settle_task.py`
  - **Criteria:** `python3 -m unittest tests/test_settle_task.py`
