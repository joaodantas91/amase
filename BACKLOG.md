# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-153: Default worker UI to detached tmux in dispatch-worker**
  - **Goal:** Update `scripts/dispatch-worker.sh` to prefer `tmux` first in terminal discovery (unless `AMASE_TERMINAL`/`TERMINAL` is set) and add a `tmux` branch in `launch_worker_ui()` using detached `new-session`/`new-window` (`-d`) in session `amase`, covered by unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.
