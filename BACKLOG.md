# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-154: Remove hardcoded /home/joao paths and fix agy models**
  - **Goal:** Update `scripts/fleet.py` to resolve `opencode`/`agy` via `shutil.which` and `os.path.expanduser` instead of `/home/joao`, fix `agy list` to `agy models` in `get_models()`, and add unit tests in `tests/test_fleet.py`.
  - **Files:** `scripts/fleet.py`, `tests/test_fleet.py`
  - **Criteria:** `python3 -m unittest tests/test_fleet.py` exits 0.

- [ ] **TASK-155: Resolve opencode/agy dynamically in status.py**
  - **Goal:** Update `scripts/status.py` to resolve `opencode`/`agy` via `shutil.which` and `os.path.expanduser` instead of hardcoded `/home/joao` paths, and cover the resolution logic in `tests/test_fleet.py`.
  - **Files:** `scripts/status.py`, `tests/test_fleet.py`
  - **Criteria:** `python3 -m unittest tests/test_fleet.py` exits 0.

- [ ] **TASK-156: Remove leftover sk-amase-master-key and user paths**
  - **Goal:** Update `scripts/designer.py` and `scripts/test-wiring.sh` to drop hardcoded `sk-amase-master-key` defaults and use environment variables instead.
  - **Files:** `scripts/designer.py`, `scripts/test-wiring.sh`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [ ] **TASK-157: Update example paths in run-task.sh and settle-task.sh**
  - **Goal:** Replace hardcoded user paths in `scripts/run-task.sh` and `scripts/settle-task.sh` with portable `$HOME` or dynamic path examples.
  - **Files:** `scripts/run-task.sh`, `scripts/settle-task.sh`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [ ] **TASK-158: Add unittest coverage for CLI wiring**
  - **Goal:** Add unit tests in `tests/test_cli_wiring.py` verifying that `scripts/designer.py`, `scripts/test-wiring.sh`, `scripts/run-task.sh`, and `scripts/settle-task.sh` contain no hardcoded `sk-amase-master-key` defaults or user paths.
  - **Files:** `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [ ] **TASK-159: Load user ~/.amase/fleet.yaml with config/fleet.yaml fallback**
  - **Goal:** Update `scripts/fleet.py` to load `pro_runner`, `pro_models`, `free_models`, and `provider_shards` from `~/.amase/fleet.yaml` falling back to `config/fleet.yaml`, with unit tests in `tests/test_fleet.py`.
  - **Files:** `scripts/fleet.py`, `tests/test_fleet.py`
  - **Criteria:** `python3 -m unittest tests/test_fleet.py` exits 0.

- [ ] **TASK-160: Decouple dispatch-worker Pro runner via fleet.py**
  - **Goal:** Update `scripts/dispatch-worker.sh` to resolve the Pro runner and models from `scripts/fleet.py` (`~/.amase/fleet.yaml` or `config/fleet.yaml`) supporting `agy`, `opencode`, `claude`, and `codex` instead of hardcoded Gemini lists, with unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.
