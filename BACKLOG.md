	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-175: Inject Capped ACCEPTED Decisions Slice Into PM Prompt Context**
  - **Goal:** Add a capped ACCEPTED decisions slice from `.amase/discovery.md` to the PM context alongside status, scope, files, and backlog signals in both decomposition and split prompts.
  - **Files:** scripts/pm.py, tests/test_pm.py
  - **Criteria:** grep -q ACCEPTED scripts/pm.py && python3 -m py_compile scripts/pm.py && python3 -m unittest tests.test_pm

- [ ] **TASK-173: Goal-Traceable PM Tasks With Dependencies**
  - **Goal:** Extend PM task output and validation with backward-compatible Traces and Depends fields and an optional one-line Decision field for important accepted decisions so each task is goal-traceable and sequencing is explicit after TASK-172.
  - **Files:** scripts/pm.py, tests/test_pm.py
  - **Criteria:** python3 -m unittest tests.test_pm && python3 -m py_compile scripts/pm.py

- [ ] **TASK-174: Stop Scout Auto-Adding Speculative Backlog Tasks**
  - **Goal:** Remove the autonomous lookahead pipeline in amase that appends Scout sanitize output directly to BACKLOG.md so speculative findings reach the backlog only through explicit reviewed amase scout --apply queuing.
  - **Files:** amase, tests/test_amase_cli.py
  - **Criteria:** bash -n amase && python3 -m unittest tests.test_amase_cli tests.test_scout
