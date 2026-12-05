# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-03: Enforce dynamic README sync and LICENSE check in tests**
  - **Goal:** Update `tests/test_cli_wiring.py` to dynamically verify all `amase --help` commands/flags appear in `README.md`, assert `LICENSE` exists, forbid `LiteLLM`/`:4000` in `README.md`, and enforce `README.md` is at most 220 lines.
  - **Files:** `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py && .amase/test-gate.sh`
