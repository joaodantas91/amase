# Sentinel Audit — TASK-189

Scope: `CHANGELOG.md:31` (TASK-189 entry) and underlying code commit `cd5f465` — `scripts/run-task.sh`, `tests/test_run_task.py`. Canonical sibling hook `scripts/dispatch-worker.sh:190-219` inspected for comparison. Audited code is unchanged between `cd5f465` and `HEAD` (`git diff cd5f465 HEAD -- scripts/run-task.sh scripts/dispatch-worker.sh tests/test_run_task.py` empty).

Verification: `.amase/test-gate.sh` exit 0 (`shellcheck` not installed — bash static analysis skipped). Findings reproduced with isolated git repos running the verbatim generated hook.

Status: `[HIGH]` x2 open. Feature progression HALTED. Remediation queued: `BACKLOG.md:1` (`TASK-SEC-01`), `BACKLOG.md:11` (`TASK-SEC-189B`), `BACKLOG.md:16` (`TASK-SEC-189`).

## Findings

- [HIGH] scripts/run-task.sh:429 — Priority P1 | Confidence HIGH — Type-bypass guard fails open on large staged diffs. Under `set -euo pipefail` (line 408), `grep -qE` exits on first match; upstream `grep -v '^+++'` receives SIGPIPE (141), so the pipeline returns non-zero and the `if` false-branch is taken, allowing the commit. Evidence: isolated pipeline `printf ... | grep '^+' | grep -v '^+++' | grep -qE '(as any|@ts-ignore)'` returned `pipeline_rc=141`; 20,000-line staged `as any` diff committed in 5/5 fresh repos (`commit_rc=0`, `blocked=0`); single-line diff correctly blocked. Same defect in canonical `scripts/dispatch-worker.sh:214`. Fix: remove `-q` and redirect stdout to `/dev/null`, or materialize added lines into a variable and grep via here-string. Regression test must use a large staged diff.

- [HIGH] scripts/run-task.sh:419 — Priority P1 | Confidence HIGH — Deletions of forbidden Red Zone files bypass the guard. `--diff-filter=ACMR` excludes `D`; the pre-change code used bare `git diff --cached --name-only` and covered deletions. Evidence: `git rm .amase/scope.md` then `git commit` → `rc=0`, no `BLOCKED` output, path removed from index. Applies to `.env*`, `.amase/scope.md`, and all five protected manifests. Same defect in canonical `scripts/dispatch-worker.sh:204`. Fix: use `--diff-filter=ACMRD` (or drop the filter).

- [MEDIUM] scripts/run-task.sh:429 — Priority P2 | Confidence HIGH — Unanchored `as any` regex both false-positives and evades. Evidence: staged `// has any meaning` in `b.ts` → commit blocked (`rc=1`, `BLOCKED` emitted); `as  any` (double space) is not matched. Fix: `\bas[[:space:]]+any\b`, case-sensitive `@ts-ignore` retained. Apply to `scripts/dispatch-worker.sh:214`.

- [LOW] scripts/run-task.sh:428 — Priority P3 | Confidence MEDIUM — Type scan pathspec covers `.ts .tsx .js .jsx .svelte` only; `.mts .cts .mjs .cjs .vue` unscanned. `.svelte` was newly added (positive). Fix: extend the pathspec list in both hook copies.

- [LOW] scripts/run-task.sh:406-434 / scripts/dispatch-worker.sh:191-219 — Priority P3 | Confidence HIGH — PONYTAIL Rung 2 duplication: the generated guard block, including `is_forbidden_file` (lines 410-417 / 195-202), is byte-identical in two files (verified via `diff -u`). No shared snippet/helper; both copies already carry the fail-open and deletion defects, so a fix to one drifts the other. Fix: source one shared snippet (e.g. `scripts/lib/precommit-guard.sh`) from both installers, or generate the legacy hook from the canonical block.

- [LOW] tests/test_run_task.py:359-390 — Priority P3 | Confidence HIGH — New regression tests cover only single-line staged diffs (`:375`, `:381`) and clean files (`:388`); none stages a large diff or a deletion, so both HIGH findings above pass the suite. Fix: add large-diff `as any` and `git rm .amase/scope.md` cases.

## Info

- [INFO] scripts/run-task.sh:405 — Heredoc changed from `<< HOOK` to `<< 'HOOK'`; worktree-derived values no longer interpolated at generation time. Positive change. No command/template injection or eval introduced; variables in the generated hook are quoted (`"$f"` at 422, `"$TS_DIFF"` at 429).
- [INFO] scripts/run-task.sh:412 — Added `.env|.env.*|*/.env|*/.env.*` at any depth; secret hygiene improved. Verified nested `sub/.env` blocked by `tests/test_run_task.py`-style staging.
- [INFO] CHANGELOG.md:31 — Markdown only; no secrets, permissions, network scope, or file-access changes.
- [INFO] scripts/dispatch-worker.sh:494 / scripts/run-task.sh:242 — Worker and orchestrator commit paths use plain `git commit`; no `--no-verify` found anywhere in `scripts/*.sh` or `amase`. `--no-verify` bypass is not evidenced in this codebase; dropped from findings.
- [INFO] BACKLOG.md:1 — `TASK-SEC-01` line precedes the `# AMASE Orchestrator Backlog` header (line 2), breaking document structure. Pre-existing, out of scope for this diff.
- [INFO] 2a85004 — TASK-189 marked `[x]` in BACKLOG while its own HIGH defect is open. Escalation is in flight (`TASK-SEC-01` worker active), so progression is not considered signed off.

Core invariants NOT verified clean: two HIGH findings open.

---

## Prior entries

- [INFO] CHANGELOG.md:22 — Markdown text only, no executable code, no secrets, no new permissions or network/file scopes.
