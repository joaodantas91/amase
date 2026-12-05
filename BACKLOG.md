# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-146: Group symbols and filter noise in outline-ast**
  - **Goal:** Update `scripts/outline-ast.py --include-symbols-only` to print each file header once instead of repeating the path on every symbol line, skip private `_`-prefixed constants and `tests/` when `--target-files` and `--filter` are unset, and add unit tests in `tests/test_outline_ast.py`.
  - **Files:** `scripts/outline-ast.py`, `tests/test_outline_ast.py`
  - **Criteria:** `python3 -m unittest tests/test_outline_ast.py` exits 0.

- [ ] **TASK-147: Dynamically filter and cap AST in generate-agent**
  - **Goal:** Update `scripts/generate-agent.sh` to extract file paths (`--target-files`) or module stems (`--filter`) from `TASK_DESC` instead of 7 hardcoded words, fall back if empty, and cap AST output to 80 lines by default, with unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/generate-agent.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [ ] **TASK-148: Update PM slice wording and keys in README**
  - **Goal:** Update `README.md` line 97 from `1–3 atomic` to `atomic` and line 22 to include Kilo/Mistral/OpenCode Zen while keeping total line count at or below 220 lines.
  - **Files:** `README.md`
  - **Criteria:** `grep -q "Kilo" README.md && ! grep -q "1–3 atomic" README.md && [ "$(wc -l < README.md)" -le 220 ] && ./.amase/test-gate.sh` exits 0.
