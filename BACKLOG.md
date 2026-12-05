# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [x] **TASK-145: Preserve nocompress blocks in prune-prompt.py**
  - **Goal:** Update `scripts/prune-prompt.py` to preserve `<!-- nocompress -->` blocks intact during prompt pruning and verify with `tests/test_reviewer.py`.
  - **Files:** `scripts/prune-prompt.py`, `tests/test_reviewer.py`
  - **Criteria:** `python3 -m unittest tests/test_reviewer.py`
