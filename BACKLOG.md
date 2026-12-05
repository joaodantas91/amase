# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [x] **TASK-01: Add MIT LICENSE and reviewer README rule**
  - **Goal:** Create a standard MIT `LICENSE` file and add a concise README sync check rule to `personas/reviewer.md` while keeping it under 3KB.
  - **Files:** `LICENSE`, `personas/reviewer.md`
  - **Criteria:** `test -f LICENSE && [ $(wc -c < personas/reviewer.md) -lt 3072 ] && .amase/test-gate.sh`

- [ ] **TASK-02: Simplify README and remove stale LiteLLM references**
  - **Goal:** Condense `README.md` to 220 lines or fewer, remove all LiteLLM/`:4000` references, document all `amase --help` commands/flags including `release`/`--no-release`, and add a License section.
  - **Files:** `README.md`
  - **Criteria:** `[ $(wc -l < README.md) -le 220 ] && ! grep -qiE 'litellm|:4000' README.md && grep -q -- '--no-release' README.md && grep -qi 'license' README.md && .amase/test-gate.sh`

- [ ] **TASK-03: Enforce dynamic README sync and LICENSE check in tests**
  - **Goal:** Update `tests/test_cli_wiring.py` to dynamically verify all `amase --help` commands/flags appear in `README.md`, assert `LICENSE` exists, forbid `LiteLLM`/`:4000` in `README.md`, and enforce `README.md` is at most 220 lines.
  - **Files:** `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py && .amase/test-gate.sh`
