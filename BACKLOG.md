- [ ] **TASK-196: Make release explicit instead of backlog-exhaustion triggered**
  - **Goal:** Remove automatic `release.py` invocation from the completion branch in `amase` while preserving all explicit `amase release` modes, and add a regression test confirming completion does not auto-release.
  - **Files:** `amase`, `tests/test_amase_cli.py`
  - **Depends:** none
  - **Traces:** User objective — explicit release control and regression coverage.
  - **Criteria:** `bash -n amase && python3 -m unittest tests.test_amase_cli && .amase/test-gate.sh` exits 0.

- [ ] **TASK-194: Add regression tests for detect-terminal.sh terminal selection precedence**
  - **Goal:** Add deterministic unit tests covering `detect_terminal_cmd` precedence (`AMASE_TERMINAL` > `TERMINAL` > kitty/wezterm sockets > `DISPLAY` candidate loop > tmux fallback) using stubbed `PATH` binaries and env isolation. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/detect-terminal.sh:8`, `scripts/detect-terminal.sh:12`, `scripts/detect-terminal.sh:29`, `scripts/detect-terminal.sh:33`, `scripts/dispatch-worker.sh:84`)
  - **Files:** `scripts/detect-terminal.sh`, `tests/test_detect_terminal.py`
  - **Criteria:** `bash -n scripts/detect-terminal.sh && python3 -m unittest tests.test_detect_terminal && .amase/test-gate.sh` exits 0.

- [ ] **TASK-195: Add unit tests for ui_network_audit.py report helpers**
  - **Goal:** Add deterministic unit tests for `create_empty_report`, `record_failed_request` default status text, `record_broken_image`, `record_console_error`, and `update_report_summary` status transitions (`PASS`/`FAIL` and counts), plus a mocked `audit_url_headless` non-Playwright path if feasible. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/ui_network_audit.py:21`, `scripts/ui_network_audit.py:38`, `scripts/ui_network_audit.py:50`, `scripts/ui_network_audit.py:60`, `scripts/ui_network_audit.py:71`, `scripts/ui_network_audit.py:84`)
  - **Files:** `scripts/ui_network_audit.py`, `tests/test_ui_network_audit.py`
  - **Criteria:** `python3 -m unittest tests.test_ui_network_audit && .amase/test-gate.sh` exits 0.

- [ ] **TASK-ENG-9F6C59DA: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-998': All worker fleet models failed without producing a valid git commit for TASK-998
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh passes.

