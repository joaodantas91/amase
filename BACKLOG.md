# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-01: Enforce monotonic task IDs across archive and counter**
  - **Goal:** Update `next_task_number` in `scripts/pm.py` to scan `BACKLOG.md`, `BACKLOG_ARCHIVE.md`, and `.amase/last_task_id` so task IDs never reset to `TASK-01`, with unit tests in `tests/test_pm.py`.
  - **Files:** `scripts/pm.py`, `tests/test_pm.py`
  - **Criteria:** `python3 -m unittest tests/test_pm.py` exits 0.

- [ ] **TASK-02: Sync scout task numbering with monotonic counter**
  - **Goal:** Update `scripts/scout.py` to use the same monotonic `next_task_number` logic across `BACKLOG.md`, `BACKLOG_ARCHIVE.md`, and `.amase/last_task_id`, verified by `tests/test_pm.py`.
  - **Files:** `scripts/scout.py`, `tests/test_pm.py`
  - **Criteria:** `python3 -m unittest tests/test_pm.py` exits 0.
