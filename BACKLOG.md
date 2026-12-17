# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-167: Detect active desktop/terminal environment**
  - **Goal:** Add a lightweight detection routine (in‑script or helper) that inspects `DISPLAY`, `WAYLAND_DISPLAY`, `TMUX`, `KITTY_LISTEN_ON`, `WEZTERM_UNIX_SOCKET`, `$TERMINAL` and known terminal binaries, and sets a `TERMINAL_CMD` variable accordingly.
  - **Files:** `scripts/dispatch-worker.sh`, `scripts/detect-terminal.sh`
  - **Criteria:** Running `builder_visible_tab=1 bash scripts/detect-terminal.sh` prints a non‑empty `TERMINAL_CMD` and `.amase/test-gate.sh` exits 0.

- [ ] **TASK-169: Fallback to detached tmux session when no GUI terminal is available**
  - **Goal:** Extend `dispatch-worker.sh` to detect the absence of any GUI terminal (no `TERMINAL_CMD`) and automatically start a detached `tmux` session for the worker, preserving the original non‑interactive behavior.
  - **Files:** `scripts/dispatch-worker.sh`, `scripts/fallback-tmux.sh`
  - **Criteria:** In a headless environment (e.g., `DISPLAY=` and `TMUX=` unset), running `builder_visible_tab=1 bash scripts/fallback-tmux.sh` creates a new tmux session named `worker_<pid>` and `.amase/test-gate.sh` exits 0.
