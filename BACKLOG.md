# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-134: Add end-of-run summary and notify-send alert in amase**
  - **Goal:** Update `amase` to print a clean summary of settled vs failed tasks with exact failure reason and trigger `notify-send` if installed when `amase` finishes or halts, with unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `amase`, `tests/test_cli_wiring.py`
  - **Criteria:** `bash -n amase && python3 -m unittest tests/test_cli_wiring.py` exits 0.
