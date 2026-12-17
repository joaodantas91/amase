# AUDIT.md — Sentinel findings

Scope: TASK-184 (`ddfd8ae` + `20ca1a0`) — `scripts/dispatch-worker.sh` runner PID/exit-status capture, `tests/test_dispatch_worker.py`.

## Findings

- [MEDIUM] `scripts/dispatch-worker.sh:322` (also :324, :328, :330) — `setsid` used with no `command -v` guard, unlike the `stdbuf` guards at :316/:327. If `setsid` is absent the background job exits 127 instantly: watchdog loop at :340 never runs, `wait` at :389 yields 127, every model fails over to `FLEET_EXHAUSTED` with the runner never launched. Priority: P2. Confidence: MEDIUM (util-linux only; repo already assumes GNU coreutils, so exposure is limited to non-Linux/minimal images).

- [MEDIUM] `scripts/dispatch-worker.sh:336` — `WORKER_PID=$!` is only the session leader when `setsid` execs in place. Empirically verified: when job control is on (`bash -m` / `set -m` / interactive BASH_ENV), `setsid` forks, `$!` points at the short-lived parent which exits immediately, so `kill -0 "$WORKER_PID"` at :340 fails on first check → the whole quota/SQLite sub-watchdog (:340-:387) is skipped, `wait` returns the parent's 0 → outcome misclassified `runner_exit_zero` at :408 while the real runner keeps running, and `kill -9 -- "-$WORKER_PID"` at :360/:381 targets an empty group. Default non-interactive path verified safe (`pid=pgid=sid`, group kill OK). Priority: P2. Confidence: MEDIUM (mechanism HIGH, exposure conditional on monitor mode).

- [LOW] `scripts/dispatch-worker.sh:821` — dispatcher-timeout cleanup path never kills `WORKER_PID`; with the runner now in its own session (:322-:330) terminal SIGHUP/SIGINT and any session/group teardown no longer reach it, so a runner can outlive its dispatcher as an orphan holding the worktree. Partially mitigated by `scripts/abort-task.sh:81` (`pkill -TERM -f "$WORKTREE_PATH"`). Priority: P3. Confidence: MEDIUM.

- [LOW] PONYTAIL Rung 2 duplication — `tests/test_dispatch_worker.py:141` `TestRunnerPipelineCapture._run_runner` re-implements `tests/test_dispatch_failover.py:30` `TestDispatchFailover._run_runner` (same runner-script extraction, worktree/orchestrator scaffolding, env and subprocess invocation; only `_extract_runner_script` is shared). Extract a single module-level `run_runner(...)` helper. Priority: P3. Confidence: HIGH.

- [INFO] `scripts/dispatch-worker.sh:360` and `:381` — `kill -9 -- "-$PID" || kill -9 "$PID" || true` silently degrades to killing an already-exited PID when the group kill fails (job-control case above); masked by `|| true`. Tied to the MEDIUM finding at :336. Priority: P3. Confidence: MEDIUM.

## Verified clean

- No hardcoded secrets/tokens, no permission/scope changes (mode unchanged 100755), no new network/IPC boundaries.
- No injection surface added: all new expansions are quoted or numeric (`kill -9 -- "-$WORKER_PID"`), `$PROMPT`/paths passed as argv, tests use `shlex.quote` for marker paths (`tests/test_dispatch_worker.py:264`).
- No JS/prototype-pollution or unsafe-deserialization surface in diff.
- Exit-status fix is real: removing the pipeline makes `$!` the runner, `wait` at :389 returns the runner status.
- `python3 -m unittest tests.test_dispatch_worker` → 13 tests OK; `.amase/test-gate.sh` → exit code 0.

No `[CRITICAL]`/`[HIGH]` findings → no `TASK-SEC-*` remediation item required; feature progression not halted.
