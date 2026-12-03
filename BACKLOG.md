# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-124: Tighten forbidden .env check in scripts/settle-task.sh**
  - **Goal:** Replace the loose substring check for “.env” with the exact regex `(^|/)\.env$` so that only a true `.env` file is rejected and `.env.example` is allowed.
  - **Files:** scripts/settle-task.sh
  - **Criteria:** `grep -qE '(^|/)\.env\$' scripts/settle-task.sh && bash -

- [ ] **TASK-121: Add new API key placeholders to .env.example**
  - **Goal:** Insert `OPEN_ROUTER_API_KEY`, `KILO_API_KEY`, `MISTRAL_API_KEY`, `OPENCODE_ZEN_API_KEY`, and `LLM7_API_KEY` entries with empty values into the root `.env.example` file.
  - **Files:** `.env.example`
  - **Criteria:** `grep -q '^OPEN_ROUTER_API_KEY=' .env.example && grep -q '^KILO_API_KEY=' .env.example && grep -q '^MISTRAL_API_KEY=' .env.example && grep -q '^OPENCODE_ZEN_API_KEY=' .env.example && grep -q '^LLM7_API_KEY=' .env.example && .amase/test-gate.sh`

- [ ] **TASK-122: Extend scripts/doctor.py to verify new API keys**
  - **Goal:** Update `scripts/doctor.py` to read the five new environment variables and emit a warning if any are unset, keeping the script lightweight and using only the Python standard library.
  - **Files:** `scripts/doctor.py`
  - **Criteria:** `grep -q 'OPEN_ROUTER_API_KEY' scripts/doctor.py && grep -q 'KILO_API_KEY' scripts/doctor.py && grep -q 'MISTRAL_API_KEY' scripts/doctor.py && grep -q 'OPENCODE_ZEN_API_KEY' scripts/doctor.py && grep -q 'LLM7_API_KEY' scripts/doctor.py && python -m py_compile scripts/doctor.py && .amase/test-gate.sh`

- [ ] **TASK-123: Implement live model discovery with cache in scripts/fleet.py**
  - **Goal:** Add `scripts/fleet.py` that scans agy and OpenCode model directories, caches the discovered model IDs in a JSON file, and exposes a `get_models()` helper.
  - **Files:** `scripts/fleet.py`
  - **Criteria:** `grep -q 'def get_models' scripts/fleet.py && grep -q 'CACHE_FILE' scripts/fleet.py && python -m py_compile scripts/fleet.py && .amase/test-gate.sh`
