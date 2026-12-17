	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [ ] **TASK-176: Resolve FLEET_EXHAUSTED Stale-Log Failover Cascade in dispatch-worker.sh**
  - **Goal:** Scope the quota/SQLite sub-watchdog greps in the generated worker runner to `LOG_FILE` bytes appended since the current model started (per-model offset, mirroring the global-log offset) so a previous model's quota error cannot instantly kill every subsequent fleet model and spuriously record `FLEET_EXHAUSTED` (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/dispatch-worker.sh:258`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_dispatch_failover.py
  - **Criteria:** `bash -n scripts/dispatch-worker.sh && python3 -m unittest tests.test_dispatch_failover && .amase/test-gate.sh` exits 0, with tests proving a pre-seeded quota line does not trigger failover but a newly appended one does

- [ ] **TASK-177: Route Designer Persona Through Policy-R-routed query_fleet**
  - **Goal:** Replace `scripts/designer.py`'s hardcoded LiteLLM localhost urllib call and `designer-fleet` default with `fleet.query_fleet(role="designer")` mirroring sentinel/scout so designer honours `.amase/config.json` `persona_routing` and the `DESIGNER_MODEL` hint instead of bypassing the model registry (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/designer.py:14`)
  - **Files:** scripts/designer.py, tests/test_designer.py
  - **Criteria:** `python3 -m py_compile scripts/designer.py && python3 -m unittest tests.test_designer && ! grep -q "localhost:4000" scripts/designer.py` exits 0
- [ ] **TASK-178: Stop Generic Error Events From Poisoning the Quota Cache in dispatch-worker.sh**
  - **Goal:** Narrow the post-run quota-recording grep in the generated worker runner so only real quota/rate-limit text triggers `quota_manager.py --record`, instead of the generic `"event":"error"` alternative that currently marks a provider exhausted for the 15-minute TTL after any ordinary worker error and feeds the `FLEET_EXHAUSTED` cascade (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/dispatch-worker.sh:371`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_stream_filter.py
  - **Criteria:** `bash -n scripts/dispatch-worker.sh && python3 -m unittest tests.test_stream_filter && .amase/test-gate.sh` exits 0, with the existing `"event":"error"` source assertion in `tests/test_stream_filter.py` replaced by a check proving a generic error line does not match the quota-recording pattern while `rate_limit_exceeded`/`HTTP 429` still does
- [ ] **TASK-179: Give Formatted Engine Incidents Stable, Collision-Free Task IDs**
  - **Goal:** Derive each `TASK-ENG-XX` identifier in `format_scout_tasks` from the incident grouping key (signature + script) rather than a per-invocation counter that restarts at 01, so re-running Scout while an incident stays pending does not regenerate an already-filed task ID or alias a different signature to an existing backlog entry (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/engine_incident.py:92`)
  - **Files:** scripts/engine_incident.py, tests/test_engine_incident.py
  - **Criteria:** `python3 -m py_compile scripts/engine_incident.py && python3 -m unittest tests.test_engine_incident && .amase/test-gate.sh` exits 0, with tests proving repeated formatting of the same pending incident yields the same ID and that two distinct signatures never share an ID
