- [ ] **TASK-SEC-01: Remediate Sentinel Audit Findings**
	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-SEC-189B: Fix pre-commit guard deletion bypass of Red Zone files**
  - **Goal:** `--diff-filter=ACMR` at `scripts/run-task.sh:419` and `scripts/dispatch-worker.sh:204` excludes `D`, so staged deletion of `.env*`, `.amase/scope.md`, or protected manifests passes the guard (reproduced: `git rm .amase/scope.md` + commit → rc=0, no BLOCKED output). Pre-change code had no filter and covered deletions. Use `--diff-filter=ACMRD` (or drop the filter); add a deletion regression test and apply to both hook copies. (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/run-task.sh:419`, `scripts/dispatch-worker.sh:204`, `AUDIT.md`)
  - **Files:** `scripts/run-task.sh`, `scripts/dispatch-worker.sh`, `tests/test_run_task.py`
  - **Criteria:** Staged deletion of `.amase/scope.md` is blocked in both hook installers; `python3 -m unittest tests/test_run_task.py && bash -n scripts/run-task.sh && bash -n scripts/dispatch-worker.sh` exits 0.

- [ ] **TASK-SEC-189: Fix pre-commit hook type-bypass guard fail-open (SIGPIPE under pipefail)**
  - **Goal:** `grep -qE` early-exit SIGPIPEs upstream `grep -v` under `set -o pipefail`, so large staged diffs containing `as any`/`@ts-ignore` pass the hook (reproduced 20000-line diff → MISSED 3/3). Remove `-q` (redirect to `/dev/null`) or materialize added lines first; apply to both hook copies; add regression test with a large staged diff. Also word-bound the `as any` pattern (`has any` false positive, `as  any` evasion). (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/run-task.sh:429`, `scripts/dispatch-worker.sh:214`, `AUDIT.md`)
  - **Files:** `scripts/run-task.sh`, `scripts/dispatch-worker.sh`, `tests/test_run_task.py`
  - **Criteria:** Large-diff regression test blocks `as any`; `python3 -m unittest tests/test_run_task.py && bash -n scripts/run-task.sh && bash -n scripts/dispatch-worker.sh` exits 0.

- [ ] **TASK-ENG-9F6C59DA: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-998': All worker fleet models failed without producing a valid git commit for TASK-998
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh passes.

- [ ] **TASK-190: Add Unit Tests for Telemetry and `amase stats` Formatting Helpers**
  - **Goal:** Create `tests/test_stats.py` covering `format_duration` boundaries (seconds/minutes/hours), `format_table_rows` field formatting and commit truncation, `compute_role_summary` aggregation, and `print_tables` empty/role ordering behavior so `amase stats` formatting is regression-protected. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/stats.py:16`, `scripts/stats.py:30`, `scripts/stats.py:51`, `amase:242`)
  - **Files:** `tests/test_stats.py`
  - **Criteria:** `python3 -m unittest tests/test_stats.py && .amase/test-gate.sh` exits 0.
