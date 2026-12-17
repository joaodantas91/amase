- [ ] **TASK-ENG-9F6C59DA: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-998': All worker fleet models failed without producing a valid git commit for TASK-998
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh passes.

- [ ] **TASK-193: Report schema v3 in init-project.sh heal and init status messages**
  - **Goal:** Update the stale `(schema v2)` summary output in `scripts/init-project.sh` to report `(schema v3)` so CLI status matches the config written by the v3 builder, and assert the output in tests. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/init-project.sh:279`, `scripts/init-project.sh:281`, `scripts/init-project.sh:21`)
  - **Files:** `scripts/init-project.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `bash -n scripts/init-project.sh && python3 -m unittest tests.test_cli_wiring && .amase/test-gate.sh` exits 0.

- [ ] **TASK-194: Add regression tests for detect-terminal.sh terminal selection precedence**
  - **Goal:** Add deterministic unit tests covering `detect_terminal_cmd` precedence (`AMASE_TERMINAL` > `TERMINAL` > kitty/wezterm sockets > `DISPLAY` candidate loop > tmux fallback) using stubbed `PATH` binaries and env isolation. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/detect-terminal.sh:8`, `scripts/detect-terminal.sh:12`, `scripts/detect-terminal.sh:29`, `scripts/detect-terminal.sh:33`, `scripts/dispatch-worker.sh:84`)
  - **Files:** `scripts/detect-terminal.sh`, `tests/test_detect_terminal.py`
  - **Criteria:** `bash -n scripts/detect-terminal.sh && python3 -m unittest tests.test_detect_terminal && .amase/test-gate.sh` exits 0.
