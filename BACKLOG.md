# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-04: Wire release command and auto-release loop hook**
  - **Goal:** Add the `amase release` subcommand, `--no-release` flag, and automatic `scripts/release.py auto` execution at the end of the `amase` backlog loop, covered by `tests/test_cli_wiring.py`.
  - **Files:** `amase`, `tests/test_cli_wiring.py`
  - **Criteria:** `bash -n amase && python3 -m unittest tests/test_cli_wiring.py` exits 0
