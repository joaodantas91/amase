	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-171: Use absolute path for RUNNER_SCRIPT in dispatch-worker.sh**
  - **Goal:** Ensure `RUNNER_SCRIPT` in `scripts/dispatch-worker.sh` is an absolute path (`$WORKTREE/.amase-run.sh`) instead of a relative path (`./.worktrees/.../.amase-run.sh`), so GUI terminals like `ptyxis` with `--working-directory="$WORKTREE"` can locate and execute it.
  - **Files:** `scripts/dispatch-worker.sh`
  - **Criteria:** `RUNNER_SCRIPT` is resolved as an absolute path and `.amase/test-gate.sh` exits 0.
