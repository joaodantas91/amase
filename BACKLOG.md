	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-172: PM Discovery-First Recommendation Prompt**
  - **Goal:** Add discovery-first PM prompting that injects a capped Accepted Decisions slice from .amase/discovery.md alongside existing status scope files and backlog signals and requires a concise plain-language proportionate recommendation combining options when useful without imposing DDD ceremony or mandatory specs or ADRs for small work while treating content-factory only as a regression example.
  - **Files:** personas/pm.md, scripts/pm.py
  - **Criteria:** grep -q ACCEPTED scripts/pm.py && grep -qi proportionate personas/pm.md && python3 -m py_compile scripts/pm.py && python3 -m unittest tests.test_pm

- [ ] **TASK-173: Goal-Traceable PM Tasks With Dependencies**
  - **Goal:** Extend PM task output and validation with backward-compatible Traces and Depends fields and an optional one-line Decision field for important accepted decisions so each task is goal-traceable and sequencing is explicit after TASK-172.
  - **Files:** scripts/pm.py, tests/test_pm.py
  - **Criteria:** python3 -m unittest tests.test_pm && python3 -m py_compile scripts/pm.py

- [ ] **TASK-174: Stop Scout Auto-Adding Speculative Backlog Tasks**
  - **Goal:** Remove the autonomous lookahead pipeline in amase that appends Scout sanitize output directly to BACKLOG.md so speculative findings reach the backlog only through explicit reviewed amase scout --apply queuing.
  - **Files:** amase, tests/test_amase_cli.py
  - **Criteria:** bash -n amase && python3 -m unittest tests.test_amase_cli tests.test_scout
