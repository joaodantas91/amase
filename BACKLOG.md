# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-19: Build standalone reviewer module and unit suite**
  - **Goal:** Create `scripts/reviewer.py` using `personas/reviewer.md` to audit repository files and diffs for code smells and bugs, with unit tests in `tests/test_reviewer.py`.
  - **Files:** `scripts/reviewer.py`, `tests/test_reviewer.py`, `personas/reviewer.md`
  - **Criteria:** `python3 -m py_compile scripts/reviewer.py && python3 -m unittest tests/test_reviewer.py` exits with code 0.

- [ ] **TASK-20: Expose sentinel, review, and scout commands in CLI**
  - **Goal:** Route `amase sentinel`, `amase review`, and `amase scout` subcommands in `amase` to their respective scripts and verify CLI wiring in `tests/test_cli_wiring.py`.
  - **Files:** `amase`, `tests/test_cli_wiring.py`
  - **Criteria:** `bash -n amase && python3 -m unittest tests/test_cli_wiring.py` exits with code 0.
