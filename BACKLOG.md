# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-149: Deduplicate .agents/skills via symlink to skills**
  - **Goal:** Replace the duplicate tracked `.agents/skills` directory with a relative symlink to `../skills` while keeping `skills/` canonical so all scripts and `.agents/skills` paths resolve.
  - **Files:** `.agents/skills`, `.amase/test-gate.sh`
  - **Criteria:** `test -L .agents/skills && [ "$(readlink .agents/skills)" = "../skills" ] && ./.amase/test-gate.sh`
