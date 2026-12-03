# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-123: Implement live model discovery with cache in scripts/fleet.py**
  - **Goal:** Add `scripts/fleet.py` that scans agy and OpenCode model directories, caches the discovered model IDs in a JSON file, and exposes a `get_models()` helper.
  - **Files:** `scripts/fleet.py`
  - **Criteria:** `grep -q 'def get_models' scripts/fleet.py && grep -q 'CACHE_FILE' scripts/fleet.py && python -m py_compile scripts/fleet.py && .amase/test-gate.sh`
