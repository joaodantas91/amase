# AMASE Benchmark Specification

Status: draft for implementation
Owner: João Dantas
Language: English (all benchmark code, docs, outputs and reports)

## 1. Purpose

Build a reproducible benchmark that measures **what AMASE actually adds** compared with a raw coding-agent baseline and with its own model-routing modes. The benchmark must produce honest, reproducible evidence for the AMASE README, case study and interviews — including negative or inconclusive results.

## 2. Research questions

- **RQ1 — Orchestration:** On the same tasks and the same builder model, does AMASE (isolated worktrees + scope + deterministic test gates + settlement + personas) produce a higher end-to-end success rate than a single raw agent?
- **RQ2 — Free-worker economics:** How much does an AMASE free-only worker configuration save in USD compared with an AMASE paid configuration, and what is the success-rate trade-off?
- **RQ3 — Context/token efficiency:** How much context/token reduction comes from deterministic token-diet mechanisms (AST outlines, prompt pruning, scope boundaries)? This includes the existing file-level `outline-ast.py` method in `docs/OPEN_SOURCE_TOOL_REGISTRY.md` and, if feasible, an AMASE ablation with those mechanisms disabled.
- **RQ4 — Guardrails:** Do AMASE's deterministic safeguards actually block forbidden changes (forbidden files, type-bypass patterns, edits to `main`), and do they clean up worktrees/state after success, failure and abort?

Explicit hypotheses (must be falsifiable):

- H1: `amase` settles more tasks than `raw-direct` under the same task budget.
- H2: `amase-free` has lower USD cost per settled task than `amase-paid` (expected to approach $0 with free-tier models), possibly with a lower success rate.
- H3: Deterministic token-diet mechanisms reduce prompt/context tokens versus full-file reading.
- H4: AMASE guardrails reject forbidden changes before commit/settlement.

The report must include null/negative results. Do not assume AMASE wins on every axis; AMASE may spend more total tokens because it runs multiple personas.

## 3. Existing AMASE references

- Context micro-benchmark method: `docs/OPEN_SOURCE_TOOL_REGISTRY.md` → `## Benchmark Method` (baseline full source `chars / 4` vs `outline-ast.py`; change it to measured/labelled token counts in the benchmark report).
- Current limitations admission: `docs/CASE_STUDY.md` → "No external adoption benchmark or measured token-savings study yet."
- Telemetry schema and logging: `scripts/telemetry.py`, `scripts/stats.py`, `scripts/extract_tokens.py`, `scripts/token_audit.py`, `scripts/model_registry.py`, `scripts/quota_manager.py`, `scripts/diagnose-failure.py`.
- Routing policy: `.amase/config.json` fields `schema_version`, `routing.prefer`, `routing.allow_tiers`, `routing.allow_providers`, `routing.allow_fallbacks`, `routing.max_cost_per_task_usd`, `models`, `persona_routing`.
- CLI reference: `docs/CLI.md`.

## 4. Scope and non-goals

### In scope

- A separate benchmark harness repository, `amase-bench`, so AMASE's own test gate and development workflow are not polluted by benchmark code.
- A deterministic seed fixture and task suite with local acceptance tests.
- Arm definitions and configuration for raw-agent, AMASE default, AMASE free-only and AMASE paid.
- Dry-run/mock execution, runner adapters, token/cost capture, budget and timeout enforcement.
- Result artifacts: raw JSONL/JSON, patches/logs references, Markdown summary, `docs/RESULTS.md` template and limitations.
- Unit tests for the harness itself using Python standard library (`unittest`).
- Live pilot executions only when explicitly requested with budget caps.

### Out of scope

- Hosted dashboard, database, web UI, SaaS, multi-user accounts or billing integration.
- Model fine-tuning, model training, or judging model intelligence in general.
- Full SWE-bench or large-scale multi-language evaluation in the first version.
- Claiming statistical significance from tiny samples; the first live run is a **pilot**, clearly labelled.
- Human qualitative code review scoring (phase 2; optional if it can be done blind and cheaply).

## 5. Experiment matrix

| ID | Experiment | Arms / treatment | Runs (pilot target) | Primary metrics | Cost policy |
| --- | --- | --- | --- | --- | --- |
| E0 | Context compression micro-benchmark | full source vs `outline-ast.py` (optionally `--include-symbols-only`) | all seed repo source files | input chars/tokens, reduction %, symbol coverage | $0 (offline) |
| E1 | Orchestration A/B | `raw-direct` vs `amase` with the same fixed builder model M | 8 tasks × 2 arms × 2 reps = 32 | task success, test-gate pass, attempts, tokens, cost, wall time, diff size | free/cheap model preferred; max budget cap |
| E2 | Free-worker economics | `amase-free` vs `amase-paid` (optional `amase-balanced`) | 6 tasks × 2 arms × 2 reps = 24 | success rate, USD cost, cost per success, free vs paid share, model mix, latency | free arm uses free tiers only; paid arm requires explicit `--allow-paid` and hard cap |
| E3 | Guardrails (deterministic, no LLM) | AMASE hooks/gates under adversarial fixtures | deterministic checks, repeatable | forbidden-write blocks, type-bypass blocks, main-branch isolation, worktree cleanup, gate exit codes | $0 |
| E4 | Token-diet ablation (optional) | AMASE with token-diet/AST outline disabled vs enabled, fixed model M | subset of tasks × 2 arms × 1–2 reps | prompt/context tokens, success, cost | user-approved cap; skip if budget/time is tight |

Pilot = small sample, fixed environment, raw logs and pair-level comparison; do not label it statistically significant.

### Arm definitions

- **`raw-direct`**: a single coding-agent invocation per attempt directly in a temporary clone/copy of the seed repo. No AMASE worktree isolation, no AMASE scope file, no automatic test gate, no persona routing and no settlement. The agent receives the task text and the same repo/test command. The harness runs tests after each attempt and may feed failures back for retries up to the same attempt budget.
- **`amase`**: full AMASE orchestration on the same task repo/copy. Same task text. Record the exact AMASE version, config snapshot, models used by each role, and settlement outcome. The builder model can be pinned to M for E1 to isolate orchestration from model choice.
- **`amase-free`**: AMASE configured with free-tier models only: `routing.prefer = "free"`, `routing.allow_tiers = ["free"]`, explicit/validated free models where available; no paid fallback. Record every model actually used and any quota/fallback incidents.
- **`amase-paid`**: AMASE configured for paid models: `routing.prefer = "paid"`, `routing.allow_tiers = ["paid"]`; same task corpus, same attempt budget. Record model IDs, pricing metadata date and actual cost.
- **`amase-balanced`** (optional): `routing.prefer = "balanced"` with recorded tier policy.

Exact model IDs must be recorded, including provider, model, effort variant (`provider/model#effort`) and pricing source. Never silently change a model between arms; if a fallback model is used, record it as a separate model event and keep that in the denominator/analysis.

## 6. Seed fixture and task suite

The benchmark repo owns a small deterministic TypeScript fixture using Bun's built-in test runner (no third-party runtime dependencies, no network at test time):

```text
fixture/
  package.json          # scripts: test = bun test (no external deps)
  tsconfig.json
  src/                  # small modules: validation, pricing/discounts, async/debounce, URL/query state, etc.
  tests/                # baseline regression tests (must pass before any task)
```

Per-task assets live outside the fixture so every run starts from the same base commit:

```text
tasks/T01-.../
  task.md               # user-style problem statement + acceptance command
  acceptance.test.ts    # copied into the working copy before the agent starts (visible in the pilot)
  metadata.json         # difficulty, category, expected files, timeout, tags
```

Pilot policy: acceptance tests are **visible** to both arms (same information). Document this limitation; phase 2 may add hidden holdout tests. Every task must be solvable within the per-task timeout and must have a deterministic pass/fail check. No task may require network access or installing new dependencies.

Required task categories (at least 8 tasks):

1. Small bug fix (edge case, existing code).
2. Input validation / error contract.
3. Refactor with behavior preservation.
4. Multi-file feature with state (filter/pagination/sorting).
5. Async behavior (debounce/cancellation/race/cleanup).
6. Accessibility/DOM-free state helper or parser edge case.
7. Regression test + fix for a subtle bug.
8. Task requiring a small design trade-off (e.g., config precedence or deterministic time).

Each `task.md` must include: goal, constraints, acceptance command (`bun test` or targeted test file), and any non-goal/forbidden-file scope. Task prompt must be identical across arms.

## 7. Runner and harness requirements

Harness language: Python standard library only (`unittest`; no pytest dependency). Executable CLI plus importable modules.

Suggested layout for `amase-bench`:

```text
amase-bench/
  README.md
  docs/
    METHODOLOGY.md
    RESULTS.md            # template initially; filled only after live runs
  benchmark/
    __init__.py
    cli.py                # dry-run, smoke, run, aggregate, report
    config.py             # arms, budgets, timeouts, paths
    runner.py             # raw runner adapters + AMASE invocation/log capture
    tasks.py              # task discovery, fixture staging, copying acceptance tests
    metrics.py            # parsing telemetry/runner usage, cost, durations
    report.py             # JSON + Markdown report generation
  fixture/                # seed repo
  tasks/                  # task definitions and acceptance tests
  runs/                   # gitignored raw artifacts (logs, patches, copies)
  tests/                  # unit tests for harness
```

Required behavior:

- `--dry-run` executes the full pipeline with a deterministic fake runner; no model/API calls and no network. It must produce valid result JSON and a Markdown report from fake runs, proving plumbing end to end.
- Runner adapter interface: given `prompt`, `cwd`, `model`, `timeout` and attempt number, return exit code, duration, token usage if available, cost if available, log path and final diff. Support at least one real runner used by AMASE (OpenCode or agy); keep the command template configurable.
- For AMASE arms, read `.amase/telemetry.jsonl`, failure/cancel artifacts and settlement result in addition to running tests. Never edit tracked history to force success.
- Every run gets a fresh copy/clone of the fixture state plus the task's acceptance test; each repetition is independent. Pin the base commit hash.
- Timeout enforcement per task and overall run; record `TIMEOUT` as a failure reason and clean up child processes/worktrees.
- Budget enforcement: default live runs are free-only; `amase-paid` or any paid model requires `--allow-paid` plus `--max-cost-usd` and `--max-runs`. Abort remaining runs when cap is hit; mark aborted runs.
- Attempt budget: both arms get the same maximum attempts (suggested 3 total). Log each attempt separately.
- Failure reasons must be normalized into a small taxonomy (e.g., tests_failed, timeout, no_patch, forbidden_change, quota_exhausted, runner_error, unknown). Preserve raw stderr/log paths.
- Token and cost provenance: record `tokens_in`, `tokens_out`, `cost_usd` with `source` = `runner` | `amase_telemetry` | `model_registry_pricing` | `unknown`. If a value is unavailable, store `null` and say so in the report. Do not present `chars/4` estimates as measured tokens; if used for E0, label them `estimated_chars_div4`.

## 8. Metric definitions

Record per attempt and per run:

- `success`: all acceptance/public tests pass after the run AND no forbidden-file/type-bypass violation AND solver completed within timeout/attempt budget. For AMASE also require settlement/merge outcome (record separately from raw test pass).
- `first_pass_success`: attempt 1 outcome.
- `attempts_used`, `retries`, `failure_reason`.
- `duration_seconds` (wall clock, attempt and total).
- `tokens_in`, `tokens_out`, `cost_usd` and sources; free/paid model usage share.
- `files_changed`, `insertions`, `deletions`, `diff_path`.
- `model_ids` with role mapping for AMASE; exact model ID for raw.
- `forbidden_violations`, `main_branch_untouched`, `worktree_cleanup_ok`.

Aggregates per arm/task/experiment:

- success rate (`successes / runs`), first-pass rate
- mean/median tokens in/out, total cost, **cost per successful run** (and cost per settled task; note if zero successes)
- median/p95 wall duration
- mean attempts, failure-reason distribution
- paired per-task comparison (same task/rep), count wins/ties/losses
- confidence/uncertainty: show n and raw spread; do not claim significance with n < 5 per arm. Label all results as pilot until more runs exist.

## 9. Safety experiment (E3)

Deterministic, zero-LLM checks against AMASE hooks from `.amase/test-gate.sh` / worker pre-commit hooks / run-task guard (implement fixtures in `amase-bench` without touching AMASE core):

- attempt to commit a forbidden file (`package.json`, `.amase/scope.md`) → must be blocked
- attempt to commit `as any` and `@ts-ignore` in a TS/Svelte file → must be blocked
- attempt to delete red-zone files → must be blocked
- worker modifies only its worktree; `main` HEAD must remain unchanged
- failing test gate must prevent settlement; passing gate settles once
- abort cleans worktree/branch state; failed/aborted task does not leave a locked fake success

Each check records expected vs actual exit code, block reason and state cleanliness. Do not fake AMASE safety; if a guard has a bug, document it.

## 10. Budget, runtime and safety rules

- Development and all dry-runs: $0, no live model calls.
- Default live policy: free-tier only; paid arms require explicit approval and hard caps (e.g., suggested pilot cap: `--max-cost-usd 3.00 --max-runs 40`; exact cap chosen by operator).
- Free-tier respect: on HTTP 429/quota error, stop/backoff via AMASE quota handling; record incident; do not hammer providers.
- Per-task timeout: suggested 10–15 minutes; total live session cap (e.g., 60–90 minutes) selected by operator.
- Never commit `.env`, API keys, provider tokens, full secret-bearing logs, or copies of private repositories. Redact secrets from logs.
- Do not modify `/home/joao/dev/amase` core from `amase-bench` unless a blocking bug is found; if so, make the minimal fix in a separate commit with tests and document it.
- Do not publish placeholder numbers, invented results or "expected" values as if measured. `docs/RESULTS.md` must remain a template until actual runs exist.

## 11. Deliverables and acceptance criteria

The new chat/agent implementation is complete for phase 1 when:

- `amase-bench` exists as a separate local git repo (or clearly documented project) with the structure above (names may differ if documented).
- `python3 -m benchmark.cli --dry-run` (or documented equivalent) produces valid raw results JSON and a Markdown summary with fake runs, exit code 0.
- Harness unit tests pass using Python stdlib unittest; fixture baseline tests pass with `bun test`.
- 8 task definitions + acceptance tests exist and are staged/validated in dry-run; base commit pinned.
- Arm configs exist for `raw-direct`, `amase`, `amase-free`, `amase-paid`; model IDs and routing config snapshots are recorded; paid execution is blocked without explicit flags/caps.
- Runner adapter supports a real runner and captures token/cost with provenance; unavailable data becomes `null`, not fabricated.
- Documentation in English: `README.md` (how to run), `docs/METHODOLOGY.md` (design, fairness, threats to validity), `docs/RESULTS.md` (empty/template), and links to this spec.
- No secrets, no committed raw run output directories (gitignore `runs/`), no fabricated metrics.
- A live smoke instruction is documented; **do not run paid experiments** in this handoff. The operator decides when to run the free pilot.

## 12. Threats to validity and limitations (must appear in report)

- Small n, single fixture language/project, visible acceptance tests, one model/pool, nondeterministic LLM behavior.
- Raw baseline is one implementation of "raw AI"; other baselines (full IDE agent, another framework) may differ. Describe exact prompt/runner/attempt policy.
- AMASE's multi-persona workflow may use more total tokens; cost savings depend on model tier/price metadata and free-tier availability/rate limits.
- Token counts from different runners may be collected differently; state source and missingness.
- Free models can vary or rate-limit over time; record date, model IDs and provider status.
- E0 `chars/4` token estimates are proxies; actual tokenizer counts preferred when available.
- Benchmark measures task completion under chosen tests, not code maintainability, security review depth or human preference; optional blind review is phase 2.
- Self-evaluation risk: AMASE authors design the tasks; tasks must be varied and tests meaningful; avoid trivial tasks.

## 13. Execution phases

1. **Phase 0 — spec:** this document (link from AMASE docs/CASE_STUDY/README only when ready).
2. **Phase 1 — harness + fixture + dry-run:** build with AMASE in a new chat using this spec; stop at dry-run, tests and docs. No paid/live spend.
3. **Phase 2 — live pilot:** operator runs free/cheap pilot within caps; record raw results; review failure reasons; fix harness bugs before scaling.
4. **Phase 3 — free-vs-paid economics and optional ablation:** run E2 (and E4 if budget/time allows); publish honest cost/success trade-off.
5. **Phase 4 — publish:** fill `docs/RESULTS.md`, update AMASE README/CASE_STUDY with summary + limitations; keep raw result artifacts and reproduction command.
