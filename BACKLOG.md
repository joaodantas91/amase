# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-01: Build SemVer release helper and tests**
  - **Goal:** Create `scripts/release.py` using Python standard library to support `record-unreleased`, `auto`/`patch`/`minor`/`major` SemVer bumps, `VERSION` and `CHANGELOG.md` updates, git tagging, and `--dry-run`, with unit tests in `tests/test_release.py`.
  - **Files:** `scripts/release.py`, `tests/test_release.py`
  - **Criteria:** `python3 -m unittest tests/test_release.py` exits 0

- [ ] **TASK-02: Add CHANGELOG baseline and reviewer breaking rule**
  - **Goal:** Create `CHANGELOG.md` with `[Unreleased]` v3.0.0 notes covering LiteLLM removal and new commands, and add a `BREAKING` change check to `personas/reviewer.md` while keeping the file under 3KB.
  - **Files:** `CHANGELOG.md`, `personas/reviewer.md`
  - **Criteria:** `python3 -c "from pathlib import Path; c=Path('CHANGELOG.md').read_text(); r=Path('personas/reviewer.md'); assert 'Unreleased' in c and '3.0.0' in c and 'BREAKING' in r.read_text() and r.stat().st_size < 3072"` exits 0

- [ ] **TASK-03: Record changelog entries on task settlement**
  - **Goal:** Update `scripts/settle-task.sh` to invoke `scripts/release.py record-unreleased` whenever a task merges cleanly.
  - **Files:** `scripts/settle-task.sh`
  - **Criteria:** `bash -n scripts/settle-task.sh && grep -q "release.py record-unreleased" scripts/settle-task.sh` exits 0

- [ ] **TASK-04: Wire release command and auto-release loop hook**
  - **Goal:** Add the `amase release` subcommand, `--no-release` flag, and automatic `scripts/release.py auto` execution at the end of the `amase` backlog loop, covered by `tests/test_cli_wiring.py`.
  - **Files:** `amase`, `tests/test_cli_wiring.py`
  - **Criteria:** `bash -n amase && python3 -m unittest tests/test_cli_wiring.py` exits 0
