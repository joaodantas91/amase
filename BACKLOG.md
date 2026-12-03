# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-03: Strip LiteLLM “:4000” check from doctor script**
  - **Goal:** Eliminate any hard‑coded LiteLLM `:4000` health‑check logic from `scripts/doctor.py`.
  - **Files:** `scripts/doctor.py`
  - **Criteria:** `! grep -q ":4000" scripts/doctor.py && ./.amase/test-gate.sh` exits with code 0.
