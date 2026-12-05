# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue


- [ ] **TASK-132: Print task description header in worker terminal**
  - **Goal:** Update `scripts/dispatch-worker.sh` to extract Title, Goal, and Files from `.amase-task-prompt.txt`, set a short title in the terminal tab, and print a 3-line task header inside the worker terminal, with unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `bash -n scripts/dispatch-worker.sh && python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [ ] **TASK-133: Surface concrete failure reason in settlement and retries**
  - **Goal:** Update `scripts/settle-task.sh` to extract the exact failing Criteria, test error, forbidden file, or git merge line as the failure Reason instead of generic `SETTLEMENT_REJECTED`, with unit tests in `tests/test_settle_task.py`.
  - **Files:** `scripts/settle-task.sh`, `tests/test_settle_task.py`
  - **Criteria:** `bash -n scripts/settle-task.sh && python3 -m unittest tests/test_settle_task.py` exits 0.

- [ ] **TASK-134: Add end-of-run summary and notify-send alert in amase**
  - **Goal:** Update `amase` to print a clean summary of settled vs failed tasks with exact failure reason and trigger `notify-send` if installed when `amase` finishes or halts, with unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `amase`, `tests/test_cli_wiring.py`
  - **Criteria:** `bash -n amase && python3 -m unittest tests/test_cli_wiring.py` exits 0.
