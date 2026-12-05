# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-125: Build defer manager module and unit tests**
  - **Goal:** Create `scripts/defer.py` to add, list, and promote `DEFER-XX` items in `.amase/discovery.md` and check `is_blocked_path()` against `.amase/scope.md` and `.amase/discovery.md`, covered by unit tests in `tests/test_defer.py`.
  - **Files:** `scripts/defer.py`, `tests/test_defer.py`
  - **Criteria:** `python3 -m unittest tests/test_defer.py` exits 0.

- [ ] **TASK-126: Filter deferred and blocked paths in pm and scout**
  - **Goal:** Update `scripts/pm.py` and `scripts/scout.py` to ignore `[DEFERRED]` sections in `.amase/discovery.md` and reject tasks touching `defer.is_blocked_path()`.
  - **Files:** `scripts/pm.py`, `scripts/scout.py`
  - **Criteria:** `python3 -m py_compile scripts/pm.py scripts/scout.py` exits 0.

- [ ] **TASK-127: Wire defer CLI command and update README**
  - **Goal:** Route `amase defer` in `amase` (`--help` and subcommand) to `scripts/defer.py` and document `amase defer` concisely in `README.md` while keeping `README.md` at <= 220 lines.
  - **Files:** `amase`, `README.md`
  - **Criteria:** `bash -n amase && test "$(wc -l < README.md)" -le 220` exits 0.

- [ ] **TASK-128: Add defer CLI wiring tests**
  - **Goal:** Update `tests/test_cli_wiring.py` to verify `amase defer` subcommand routing and `--help` output.
  - **Files:** `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.
