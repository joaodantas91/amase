# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-05: Document CLI flags and License in README**
  - **Goal:** Document all `amase --help` commands and flags including `release` and `--no-release` in `README.md` and add a License section.
  - **Files:** `README.md`
  - **Criteria:** `grep -q -- '--no-release' README.md && grep -qi 'license' README.md && .amase/test-gate.sh`

- [ ] **TASK-06: Condense README to 220 lines or fewer**
  - **Goal:** Trim redundant prose and examples in `README.md` so the file is 220 lines or fewer while preserving CLI documentation and the License section.
  - **Files:** `README.md`
  - **Criteria:** `[ $(wc -l < README.md) -le 220 ] && ! grep -qiE 'litellm|:4000' README.md && grep -q -- '--no-release' README.md && grep -qi 'license' README.md && .amase/test-gate.sh`

- [ ] **TASK-03: Enforce dynamic README sync and LICENSE check in tests**
  - **Goal:** Update `tests/test_cli_wiring.py` to dynamically verify all `amase --help` commands/flags appear in `README.md`, assert `LICENSE` exists, forbid `LiteLLM`/`:4000` in `README.md`, and enforce `README.md` is at most 220 lines.
  - **Files:** `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py && .amase/test-gate.sh`
