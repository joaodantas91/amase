# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-128: Add defer CLI wiring tests**
  - **Goal:** Update `tests/test_cli_wiring.py` to verify `amase defer` subcommand routing and `--help` output.
  - **Files:** `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.
