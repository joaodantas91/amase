# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-114: Ignore and Untrack Runtime Artifacts Across Git and Scripts**
  - **Goal:** Exclude `.amase-*` and `.amase_*` patterns in `.gitignore` and initialization scripts, untrack existing tracked `.amase-*` files, and ensure worker auto-commit skips staging them.
  - **Files:** `.gitignore`, `scripts/init-project.sh`, `scripts/run-task.sh`, `scripts/dispatch-worker.sh`
  - **Criteria:** bash -n scripts/init-project.sh && bash -n scripts/run-task.sh && bash -n scripts/dispatch-worker.sh && grep -qE "^\.amase[-_]\*" .gitignore && .amase/test-gate.sh

- [ ] **TASK-115: Remove Legacy Unreferenced Scripts and Update References**
  - **Goal:** Delete obsolete scripts `scripts/opencode-fleet`, `scripts/scout-tools.py`, and `scripts/switch-model`, verifying no active references remain across tracked code and docs.
  - **Files:** `scripts/opencode-fleet`, `scripts/scout-tools.py`, `scripts/switch-model`
  - **Criteria:** test ! -e scripts/opencode-fleet && test ! -e scripts/scout-tools.py && test ! -e scripts/switch-model && ! git grep -Eq "opencode-fleet|scout-tools\.py|switch-model" -- ':!BACKLOG.md' && .amase/test-gate.sh

- [ ] **TASK-116: Document New CLI Commands, Flags, Personas, and Schema in README.md + CLI Sync Test**
  - **Goal:** Update `README.md` to document `amase run`, `amase research`, CLI flags (`--headless`, `--pro`, `--once`, `--set-tier`), Project Manager and Researcher personas, updated config schema, and new scripts (fixing `/home/joao/dev/orchestrator` -> `/home/joao/dev/amase` and `$0` fleet wording), and add README CLI command/flag sync assertions in `tests/test_cli_wiring.py`.
  - **Files:** `README.md`, `tests/test_cli_wiring.py`
  - **Criteria:** grep -q "amase run" README.md && grep -q "amase research" README.md && grep -q -- "--headless" README.md && grep -q -- "--set-tier" README.md && grep -q "Project Manager" README.md && grep -q "Researcher" README.md && python3 -m unittest tests/test_cli_wiring.py && .amase/test-gate.sh

- [ ] **TASK-117: Prioritize gemini-4-hydrogen-medium in Builder Pro Dispatch & Deduplicate Post-Settle Sentinel**
  - **Goal:** Promote `agy/gemini-4-hydrogen-medium` as primary model before `gemini-3.8-flash` in `FLEET_MODELS` Pro tier dispatch, and remove duplicate post-settle sentinel execution from the `amase` orchestrator loop.
  - **Files:** `scripts/dispatch-worker.sh`, `amase`
  - **Criteria:** grep -q 'agy/gemini-4-hydrogen-medium' scripts/dispatch-worker.sh && ! grep -q 'sentinel.py' amase && bash -n scripts/dispatch-worker.sh && bash -n amase && .amase/test-gate.sh

- [ ] **TASK-118: Parse agy JSON Token Usage in Fleet and Settlement Scripts**
  - **Goal:** Extract and record input and output token usage directly from agy output in `scripts/fleet.py` and `scripts/settle-task.sh` instead of falling back to stale OpenCode SQLite rows when agy ran.
  - **Files:** `scripts/fleet.py`, `scripts/settle-task.sh`, `tests/test_fleet.py`
  - **Criteria:** python3 -m unittest tests/test_fleet.py && bash -n scripts/settle-task.sh && .amase/test-gate.sh

- [ ] **TASK-119: Add free‑API routing entries to LiteLLM config**
  - **Goal:** Insert Kilo, Mistral, OpenCode Zen, and LLM7.io base URLs into `config/litellm-config.yaml` so LiteLLM can route free‑model calls without hard‑coded secrets.
  - **Files:** `config/litellm-config.yaml`
  - **Criteria:** `grep -q 'api.kilo.ai/api/gateway' config/litellm-config.yaml && grep -q 'api.mistral.ai/v1' config/litellm-config.yaml && grep -q 'opencode.ai/zen/v1' config/litellm-config.yaml && grep -q 'api.llm7.io/v1' config/litellm-config.yaml && python -c "import yaml,sys; yaml.safe_load(open('config/litellm-config.yaml'))" && .amase/test-gate.sh`

- [ ] **TASK-120: Wire environment‑based URLs into fleet script**
  - **Goal:** Modify `scripts/fleet.py` to read `KILO_API_URL`, `MISTRAL_API_URL`, `OPENCODE_ZEN_API_URL`, and `LLM7_API_URL` from `os.environ` and use them when constructing API requests.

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
