# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-01: Add validation & removal flag to scripts/pm.py with unit tests**
  - **Goal:** Implement pre‑write validation that rejects empty or truncated `Criteria` strings and unbalanced quotes, add a `--remove TASK_ID` CLI option to delete pending tasks, and provide a passing unit test suite.
  - **Files:** `scripts/pm.py`, `tests/test_pm.py`
  - **Criteria:** `python -m unittest discover -s tests -p "test_pm.py"` exits with code 0.

- [ ] **TASK-02: Add P0‑P3 priority, Depends parsing, cycle‑safe reorder_backlog helper, and tests**
  - **Goal:** Extend `scripts/archive_backlog.py` to recognize priority flags P0‑P3 and a `Depends:` field, implement a `reorder_backlog` helper that reorders entries respecting dependencies while detecting cycles, and provide a passing unit‑test suite in `tests/test_archive_backlog.py`.
  - **Files:** `scripts/archive_backlog.py`, `tests/test_archive_backlog.py`
  - **Criteria:** `.amase/test-gate.sh` exits with code 0.

- [ ] **TASK-03: Add “reorder” subcommand to amase CLI**
  - **Goal:** Implement a new `amase reorder` command that calls the `reorder_backlog` helper from `scripts/archive_backlog.py` and verify its behavior with a unit test.
  - **Files:** `amase`, `scripts/archive_backlog.py`, `tests/test_amase_reorder.py`
  - **Criteria:** `.amase/test-gate.sh` exits with code 0.

- [ ] **TASK-04: Forward `amase task --remove` flag to `scripts/pm.py` with CLI wiring test**
  - **Goal:** Update `amase` to forward the `task --remove` flag to `scripts/pm.py` and add a unit test verifying the CLI wiring in `tests/test_cli_wiring.py`.
  - **Files:** `amase`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest discover -s tests -p "test_cli_wiring.py"` exits with code 0.

- [ ] **TASK-05: Enforce max 2 files atomicity guard and remove max_tasks=3 cap in scripts/pm.py**
  - **Goal:** Update `scripts/pm.py` to enforce a maximum of 2 files per task for weak-AI atomicity and remove the `max_tasks=3` cap, with unit tests covering both behaviors in `tests/test_pm.py`.
  - **Files:** `scripts/pm.py`, `tests/test_pm.py`
  - **Criteria:** `python3 -m unittest discover -s tests -p "test_pm.py"` exits with code 0.

- [ ] **TASK-07: Wire retry failure feedback and auto-split on repeated failure in `scripts/run-task.sh`**
  - **Goal:** Update `scripts/run-task.sh` to pass previous failure output into retry prompts and invoke `scripts/pm.py --split` automatically when a task fails repeatedly.
  - **Files:** `scripts/run-task.sh`
  - **Criteria:** `bash -n scripts/run-task.sh && .amase/test-gate.sh` exits with code 0.

- [ ] **TASK-08: Rename config/litellm-config.yaml to config/fleet.yaml**
  - **Goal:** Rename `config/litellm-config.yaml` to `config/fleet.yaml` so fleet endpoint configuration is decoupled from LiteLLM.
  - **Files:** `config/litellm-config.yaml`, `config/fleet.yaml`
  - **Criteria:** `test ! -f config/litellm-config.yaml && test -f config/fleet.yaml` exits with code 0.

- [ ] **TASK-09: Add Kilo Code, Mistral AI, and OpenCode Zen HTTP to fleet config and shards**
  - **Goal:** Add Kilo Code (`https://api.kilo.ai/api/gateway`), Mistral AI (`https://api.mistral.ai/v1`), and OpenCode Zen HTTP (`https://opencode.ai/zen/v1`) endpoints to `config/fleet.yaml` and `PROVIDER_SHARDS` in `scripts/fleet.py`.
  - **Files:** `config/fleet.yaml`, `scripts/fleet.py`
  - **Criteria:** `python3 -m py_compile scripts/fleet.py && .amase/test-gate.sh` exits with code 0.

- [ ] **TASK-10: Update scripts/doctor.py to check new provider API keys and remove check_litellm**
  - **Goal:** Update `scripts/doctor.py` to check `KILO_API_KEY`, `MISTRAL_API_KEY`, and `OPENCODE_ZEN_API_KEY` environment variables and remove `check_litellm`.
  - **Files:** `scripts/doctor.py`
  - **Criteria:** `python3 -m py_compile scripts/doctor.py && .amase/test-gate.sh` exits with code 0.

- [ ] **TASK-11: Add --split CLI mode for decomposing failed backlog items**
  - **Goal:** Implement `--split` CLI mode in `scripts/pm.py` to decompose a failed backlog item into smaller atomic sub-tasks, covered by unit tests in `tests/test_pm.py`.
  - **Files:** `scripts/pm.py`, `tests/test_pm.py`
  - **Criteria:** `python3 -m py_compile scripts/pm.py && python3 -m unittest tests/test_pm.py` exits with code 0.

- [ ] **TASK-12: Implement direct provider HTTP dispatch from YAML without localhost proxy**
  - **Goal:** Update `scripts/fleet.py` to dispatch HTTP requests directly to provider endpoints configured in YAML without routing through a localhost proxy, and add unit tests in `tests/test_fleet.py`.
  - **Files:** `scripts/fleet.py`, `tests/test_fleet.py`
  - **Criteria:** `python3 -m py_compile scripts/fleet.py && python3 -m unittest tests/test_fleet.py` exits with code 0.

- [ ] **TASK-13: Replace hardcoded model fallback with live lookup and updated default**
  - **Goal:** Replace hardcoded `gemini-3.8-flash` references with live `get_models()` resolution and `gemini-4-hydrogen-low` as the default fallback in `scripts/fleet.py` and `scripts/dispatch-worker.sh`.
  - **Files:** `scripts/fleet.py`, `scripts/dispatch-worker.sh`
  - **Criteria:** `python3 -m py_compile scripts/fleet.py && bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh` exits with code 0.

- [ ] **TASK-14: Negative-cache invalid model errors in quota manager**
  - **Goal:** Update `scripts/quota_manager.py` to negative-cache invalid model errors and add unit tests in `tests/test_quota_manager.py`.
  - **Files:** `scripts/quota_manager.py`, `tests/test_quota_manager.py`
  - **Criteria:** `python3 -m py_compile scripts/quota_manager.py && python3 -m unittest tests/test_quota_manager.py` exits with code 0.

- [ ] **TASK-15: Skip model abort logging during worker dispatch**
  - **Goal:** Update `scripts/dispatch-worker.sh` to skip `MODEL_ABORT` logging when handling invalid model errors.
  - **Files:** `scripts/dispatch-worker.sh`
  - **Criteria:** `bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh` exits with code 0.

- [ ] **TASK-16: Add confidence, priority, and evidence requirements to review personas**
  - **Goal:** Update `personas/sentinel.md`, `personas/reviewer.md`, and `personas/scout.md` to require `Confidence` (`HIGH`/`MEDIUM`/`LOW`), `Priority` (`P0`-`P3`), and `file:line` evidence while keeping each file under 3KB.
  - **Files:** `personas/sentinel.md`, `personas/reviewer.md`, `personas/scout.md`
  - **Criteria:** `python3 -c "import pathlib; [assert_ok := (p.stat().st_size < 3072 and all(k in p.read_text() for k in ('HIGH', 'MEDIUM', 'LOW', 'P0', 'P3', 'file:line'))) or (_ for _ in ()).throw(AssertionError(p)) for p in map(pathlib.Path, ['personas/sentinel.md', 'personas/reviewer.md', 'personas/scout.md'])]" && .amase/test-gate.sh` exits with code 0.

- [ ] **TASK-17: Add finding filter, dedupe, cap, and apply gating to sentinel**
  - **Goal:** Update `scripts/sentinel.py` to enforce deterministic `file:line` filtering, deduplication, a cap of 8 findings, report-only default, and `--apply` HIGH-confidence gating, with unit tests in `tests/test_sentinel.py`.
  - **Files:** `scripts/sentinel.py`, `tests/test_sentinel.py`
  - **Criteria:** `python3 -m py_compile scripts/sentinel.py && python3 -m unittest tests/test_sentinel.py` exits with code 0.

- [ ] **TASK-18: Support Priority and Confidence scoring plus --apply backlog queueing in scout**
  - **Goal:** Update `scripts/scout.py` to parse and score `Priority` (`P0`-`P3`) and `Confidence` (`HIGH`/`MEDIUM`/`LOW`) on findings, default to report-only output, and queue eligible findings into `BACKLOG.md` when `--apply` is passed, with unit tests in `tests/test_scout.py`.
  - **Files:** `scripts/scout.py`, `tests/test_scout.py`
  - **Criteria:** `python3 -m py_compile scripts/scout.py && python3 -m unittest tests/test_scout.py` exits with code 0.

- [ ] **TASK-19: Build standalone reviewer module and unit suite**
  - **Goal:** Create `scripts/reviewer.py` using `personas/reviewer.md` to audit repository files and diffs for code smells and bugs, with unit tests in `tests/test_reviewer.py`.
  - **Files:** `scripts/reviewer.py`, `tests/test_reviewer.py`, `personas/reviewer.md`
  - **Criteria:** `python3 -m py_compile scripts/reviewer.py && python3 -m unittest tests/test_reviewer.py` exits with code 0.

- [ ] **TASK-20: Expose sentinel, review, and scout commands in CLI**
  - **Goal:** Route `amase sentinel`, `amase review`, and `amase scout` subcommands in `amase` to their respective scripts and verify CLI wiring in `tests/test_cli_wiring.py`.
  - **Files:** `amase`, `tests/test_cli_wiring.py`
  - **Criteria:** `bash -n amase && python3 -m unittest tests/test_cli_wiring.py` exits with code 0.
