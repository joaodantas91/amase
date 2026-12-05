# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-150: Prioritize agy/gemini-4-hydrogen-low first for workers**
  - **Goal:** Update `PRO_MODELS` in `scripts/dispatch-worker.sh` to order `agy/gemini-4-hydrogen-low` (`*-low`) first before medium/high variants and add a corresponding unit test in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.
