# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-01: Rename LiteLLM config and make fleet.py load it via urllib**
  - **Goal:** Rename `config/litellm-config.yaml` to `config/fleet.yaml` and update `scripts/fleet.py` to read the new file directly with `urllib.request` (no `localhost:4000` proxy).
  - **Files:** `config/litellm-config.yaml`, `config/fleet.yaml`, `scripts/fleet.py`
  - **Criteria:**  

- [ ] **TASK-02: Delete obsolete start‑proxy script**
  - **Goal:** Remove the unused `scripts/start-proxy.sh` file from the repository.
  - **Files:** `scripts/start-proxy.sh`
  - **Criteria:** `! test -f scripts/start-proxy.sh && ./.amase/test-gate.sh` exits with code 0.

- [ ] **TASK-03: Strip LiteLLM “:4000” check from doctor script**
  - **Goal:** Eliminate any hard‑coded LiteLLM `:4000` health‑check logic from `scripts/doctor.py`.
  - **Files:** `scripts/doctor.py`
  - **Criteria:** `! grep -q ":4000" scripts/doctor.py && ./.amase/test-gate.sh` exits with code 0.
