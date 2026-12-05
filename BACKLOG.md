# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-148: Update PM slice wording and keys in README**
  - **Goal:** Update `README.md` line 97 from `1–3 atomic` to `atomic` and line 22 to include Kilo/Mistral/OpenCode Zen while keeping total line count at or below 220 lines.
  - **Files:** `README.md`
  - **Criteria:** `grep -q "Kilo" README.md && ! grep -q "1–3 atomic" README.md && [ "$(wc -l < README.md)" -le 220 ] && ./.amase/test-gate.sh` exits 0.
