# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-151: Fix worker header Title/Goal/Files extraction**
  - **Goal:** Update `scripts/dispatch-worker.sh` to extract real `Goal` and `Files` from `BACKLOG.md` for `TASK_NAME` (with prompt file-path fallback), avoid duplicating `Goal` when equal to `Title`, and omit empty `Files`, with unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [ ] **TASK-152: Remove default notify-send alerts in amase**
  - **Goal:** Remove default `notify-send` calls from `amase` while keeping the terminal AMASE Run Summary block, and update `tests/test_cli_wiring.py` to verify.
  - **Files:** `amase`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.
