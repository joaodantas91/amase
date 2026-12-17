	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [x] **TASK-178: Stop Generic Error Events From Poisoning the Quota Cache in dispatch-worker.sh**
  - **Goal:** Narrow the post-run quota-recording grep in the generated worker runner so only real quota/rate-limit text triggers `quota_manager.py --record`, instead of the generic `"event":"error"` alternative that currently marks a provider exhausted for the 15-minute TTL after any ordinary worker error and feeds the `FLEET_EXHAUSTED` cascade (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/dispatch-worker.sh:371`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_stream_filter.py
  - **Criteria:** `bash -n scripts/dispatch-worker.sh && python3 -m unittest tests.test_stream_filter && .amase/test-gate.sh` exits 0, with the existing `"event":"error"` source assertion in `tests/test_stream_filter.py` replaced by a check proving a generic error line does not match the quota-recording pattern while `rate_limit_exceeded`/`HTTP 429` still does

- [ ] **TASK-179: Give Formatted Engine Incidents Stable, Collision-Free Task IDs**
  - **Goal:** Derive each `TASK-ENG-XX` identifier in `format_scout_tasks` from the incident grouping key (signature + script) rather than a per-invocation counter that restarts at 01, so re-running Scout while an incident stays pending does not regenerate an already-filed task ID or alias a different signature to an existing backlog entry (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/engine_incident.py:92`)
  - **Files:** scripts/engine_incident.py, tests/test_engine_incident.py
  - **Criteria:** `python3 -m py_compile scripts/engine_incident.py && python3 -m unittest tests.test_engine_incident && .amase/test-gate.sh` exits 0, with tests proving repeated formatting of the same pending incident yields the same ID and that two distinct signatures never share an ID
- [ ] **TASK-180: Make Worker Fleet Exhaustion Fail Loudly With a Verifiable Syntax Check**
  - **Goal:** Replace the vacuous `py_compile ... || bash -n ...` check for `scripts/dispatch-worker.sh` with a plain `bash -n` that fails on syntax errors, so a broken dispatcher cannot hide behind `FLEET_EXHAUSTED` (`Priority`: `P0`, `Confidence`: `MEDIUM`, `Evidence`: `scripts/dispatch-worker.sh:450`, `scripts/dispatch-worker.sh:697`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_dispatch_worker.py
  - **Criteria:** `bash -n scripts/dispatch-worker.sh && python3 -m unittest tests.test_dispatch_worker && .amase/test-gate.sh` exits 0, with the test asserting that `bash -n` on a deliberately broken copy of the script exits non-zero
- [ ] **TASK-181: Block Forbidden Files and Type Bypasses in Worker Worktree Pre-Commit Hook**
  - **Goal:** Install a `.git/hooks/pre-commit` in each worker worktree that rejects staged files matching the Red Zone (`as any`, `@ts-ignore`, `.env*`) before the worker burns tokens in a retry loop (`Priority`: `P1`, `Confidence`: `MEDIUM`, `Evidence`: `.amase/discovery.md` "Pre-Commit Sandboxing Hook"; worktree setup in `scripts/dispatch-worker.sh:462`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_precommit_hook.py
  - **Criteria:** `python3 -m unittest tests.test_precommit_hook && .amase/test-gate.sh` exits 0, with tests proving the hook exits non-zero when a staged file contains `@ts-ignore` or a forbidden `.env` path and exits 0 for a clean staged file
- [ ] **TASK-ENG-01: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-01': All worker fleet models failed without producing a valid git commit for TASK-01
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** python3 -m py_compile scripts/dispatch-worker.sh 2>/dev/null || bash -n scripts/dispatch-worker.sh; .amase/test-gate.sh passes.
