# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-170: Default USE_GUI_TAB to 1 when builder_visible_tab is true and display is available**
  - **Goal:** Update `scripts/dispatch-worker.sh` so `USE_GUI_TAB` defaults to `1` when `BUILDER_VISIBLE_TAB` is `true`, `TERMINAL_BIN` is non-empty, and `DISPLAY` or `WAYLAND_DISPLAY` is set (unless `AMASE_GUI_TAB=0` is explicitly set).
  - **Files:** `scripts/dispatch-worker.sh`
  - **Criteria:** `AMASE_GUI_TAB` is not required to open a visible terminal tab when `builder_visible_tab` is `true` and a GUI display/terminal is present, and `.amase/test-gate.sh` exits 0.
