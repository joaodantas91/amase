# AMASE — Case Study

## Context

AMASE (Autonomous Multi-Agent Swarm Engine) is an open-source CLI for running coding agents unattended against a backlog. It was built in November 2026 and validated on a separate TypeScript/Svelte browser-extension project with agent-assisted implementation under automated verification gates.

The project explores a practical question: **what has to surround an LLM coding loop before you can trust it to run without a human watching every step?**

## Problem

Naive agent loops have predictable failure modes:

1. **Branch pollution and collisions** — agents edit `main` or overlap with each other.
2. **Unverified "done"** — an agent reports success without tests, linters or typechecks passing.
3. **Model fragility** — one provider quota/outage stops the whole run; per-task model choice is ad hoc.
4. **Cost and context drift** — large prompts, duplicated context and unbounded scope silently inflate cost.
5. **Ops blindness** — no telemetry, no incident trail, no clean way to abort or settle a task.
6. **Release surprise** — version bumps and tags happen as side effects instead of explicit decisions.

## Constraints

- Local-first CLI, no hosted service required.
- Provider- and runner-agnostic model selection (no single vendor hardcoded).
- Human-on-the-loop, not human typing every step.
- Deterministic verification using repository-native tools.
- Strict separation between orchestration code and project code.

## Architecture

```text
Backlog (BACKLOG.md / amase task)
  -> PM persona decomposes into TASK slices with files + acceptance criteria
  -> dispatch-worker.sh creates isolated .worktrees/<TASK-ID>
  -> model_registry.py resolves ordered candidates for the persona role
       explicit persona_routing -> policy fallback tiers -> discovery
  -> worker executes in the worktree with scoped prompt + AST outline
  -> test gate + diff audit
       fail -> retry/failover/circuit-break
       pass -> settle-task.sh: merge, backlog update, prune worktree
  -> telemetry + stats + incidents
  -> amase release (explicit SemVer bump/commit/tag)
```

Key components:

- `amase` — 933-line Bash CLI with subcommands for init, models, config, task, research, review, sentinel, scout, parallel, abort, defer, release, stats, incidents, ui-check, test-wiring.
- `scripts/model_registry.py` — discovers model metadata from OpenCode/agy/Ollama, merges overrides, resolves persona lists with tier/cost/fallback policy and effort variants.
- `scripts/dispatch-worker.sh`, `run-task.sh`, `settle-task.sh` — worktree lifecycle, prompt assembly, gates, merge and cleanup.
- `scripts/outline-ast.py`, `token_audit.py`, `prune-prompt.py`, `extract_tokens.py` — context/token diet.
- `scripts/telemetry.py`, `stats.py`, `engine_incident.py`, `diagnose-failure.py` — telemetry, cost estimates and incident-driven follow-up tasks.
- `scripts/ui_validator.py`, `ui_mcp_server.py`, `ui_network_audit.py` — UI layout/asset/console validation exposed as CLI and MCP tool.
- `personas/` + `prompts/` — role specs and shared directives (scope discipline, token-diet rules, review checklist).
- `tests/` — 38 Python test files covering CLI wiring, routing, quota handling, dispatch/failover, discovery, hooks, telemetry, UI validators and settlement helpers.

## Key decisions and trade-offs

| Decision | Why | Trade-off |
| --- | --- | --- |
| Isolated git worktree per task | Keeps active branch safe and makes aborts/cleanup mechanical | Extra disk/git overhead; long-lived worktrees need pruning |
| Deterministic test gate before settlement | Agent claims are not trusted; exit code is evidence | Projects need a working local test command; slow suites slow the loop |
| Explicit per-persona model pools + policy fallback | Use strong models for coding/planning, cheap/free for scanning/QA; survive quota exhaustion | More configuration surface; discovery can find low-quality models unless filtered |
| Provider-agnostic registry | Avoid lock-in; local Ollama allowed via explicit opt-in | Requires maintaining adapters for runner CLIs |
| Scope files, defer list and AST outlines | Bound diffs and reduce context re-billing | Upfront planning discipline; over-strict scope can block legitimate edits |
| Pre-commit guard blocking forbidden paths/patterns | Prevent agents from widening their own sandbox (`package.json`, `as any`, `@ts-ignore`) | False positives require explicit override/bypass handling |
| Explicit release only | Avoid surprising version bumps/tags after backlog completion | Human remembers to run `amase release` |
| Visible worker terminal tabs by default | Operator can see what agents are doing; safer on a workstation | Needs `--headless` for non-GUI/tmux/CI contexts |

## Evidence

- 202 tracked files; 29 Python modules, 8 Bash scripts, 1 JS heuristics module; 933-line Bash CLI.
- 451 Python unit test functions across 38 test files; `.amase/test-gate.sh` passes locally (syntax, compile, prompt budget, tool self-tests, unittest suite, wiring dry-run).
- MIT license; version tags through `v4.0.1`; `CHANGELOG.md` documents schema v3 routing, model discovery and security hardening.
- Used as the development harness on a separate TypeScript/Svelte browser-extension project, with strict typecheck and automated tests as settlement gates.

## Failure modes observed and lessons

- **Fleet exhaustion:** when every candidate model fails or a task produces no commit, the loop must stop cleanly rather than spin; added explicit failure handling, incident grouping and abort/diagnose flows.
- **Stale worktrees/locks:** interrupted runs can leave state behind; explicit abort and worktree validation prevent false "fleet exhausted" errors and accidental reuse.
- **Config migration:** schema v3 rejects v2 configs instead of guessing; explicit errors beat silent misrouting.
- **Documentation drift:** the first README read like an internal CLI manual; a project needs a problem-first README and case study separate from the command reference.
- **Scope creep:** orchestration features multiply quickly; the useful core is worktrees + gates + routing + settlement. Everything else should justify its maintenance cost.

## Limitations

- Requires an external agent runner CLI and credentials; not a hosted product.
- Linux-centric terminal tab / `systemd-inhibit` integration (headless mode exists for other environments).
- No external adoption benchmark or measured token-savings study yet; cost figures come from configured model metadata. A reproducible benchmark plan (raw-agent baseline, free vs paid routing, guardrails, token-diet experiments) is specified in [`BENCHMARK_SPEC.md`](BENCHMARK_SPEC.md); live results are pending.
- No web dashboard; observability is CLI + JSONL telemetry.
- Early-stage project: APIs, config schema and docs may change.

## Interview talking points

- Why "agent said done" is not evidence, and how the test gate + diff audit enforce truth.
- How worktree isolation changes failure recovery compared with running agents on a working branch.
- Routing policy design: explicit per-role pools, cost-aware fallback, quota cooldowns and discovery adapters.
- How the system was used on a real TypeScript/Svelte project with strict typecheck and automated tests as settlement gates.
- What you would simplify: keep the core loop small, measure before adding personas/features, and treat docs/demo as part of the product.
