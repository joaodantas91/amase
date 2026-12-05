# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-159: Load user ~/.amase/fleet.yaml with config/fleet.yaml fallback**
  - **Goal:** Update `scripts/fleet.py` to load `pro_runner`, `pro_models`, `free_models`, and `provider_shards` from `~/.amase/fleet.yaml` falling back to `config/fleet.yaml`, with unit tests in `tests/test_fleet.py`.
  - **Files:** `scripts/fleet.py`, `tests/test_fleet.py`
  - **Criteria:** `python3 -m unittest tests/test_fleet.py` exits 0.

- [ ] **TASK-160: Decouple dispatch-worker Pro runner via fleet.py**
  - **Goal:** Update `scripts/dispatch-worker.sh` to resolve the Pro runner and models from `scripts/fleet.py` (`~/.amase/fleet.yaml` or `config/fleet.yaml`) supporting `agy`, `opencode`, `claude`, and `codex` instead of hardcoded Gemini lists, with unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.
