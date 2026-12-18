# AMASE — Autonomous Multi-Agent Swarm Engine

**Open-source CLI for running autonomous coding agents against a backlog with isolated git worktrees, deterministic test gates and cost-aware model routing.**

Built with Python 3 + Bash · MIT License · v4.0.1

## Problem

Unattended coding-agent loops fail in predictable ways: agents edit the main branch or collide with each other, "done" is declared without passing tests, one exhausted model blocks the whole run, and long prompts burn context and money. AMASE wraps those loops in engineering constraints:

- every task runs in an **isolated git worktree** on its own branch;
- a task is only settled after a **deterministic test gate** and diff audit pass;
- **models are routed by role and cost** (explicit per-persona pools, provider-agnostic discovery, fallback and quota cooldowns);
- **scope and token budgets** are enforced by host-side scripts and structured personas;
- **release is explicit** (`amase release`), never an automatic side effect.

## What it does

- **Isolated worktree execution** — tasks run in `.worktrees/<TASK-ID>`, never polluting `main`.
- **Pre-commit sandboxing** — executable hooks block forbidden files (`package.json`, `.amase/scope.md`) and unsafe patterns (`as any`, `@ts-ignore`).
- **Provider- and runner-agnostic model routing** — `scripts/model_registry.py` discovers models from installed runners (OpenCode, agy, Ollama), overlays declared metadata, and resolves ordered per-persona candidates from an explicit policy (`free`, `local`, `paid`, `balanced`).
- **Cost and quota awareness** — free/paid classification, cheapest-first paid fallbacks, per-task cost metadata, model-level cooldown caches to survive exhausted quotas.
- **Token-diet governance** — scope boundaries, local AST symbol extraction (`scripts/outline-ast.py`), compact prompt assembly and full host-side offloading of worktrees, settlement and telemetry.
- **Persona fleet** — Builder, Project Manager, Researcher, Scout, Sentinel, Designer, Reviewer and Coordinator under `personas/`.
- **Deterministic settlement** — test gate → diff audit → merge → backlog update → worktree prune, with telemetry and `amase stats`.
- **UI validation & MCP** — `amase ui-check` validates layout/assets/console errors and `scripts/ui_mcp_server.py` exposes `validate_ui` over stdio for MCP-compatible IDEs.
- **Visible worker tabs by default** — each worker opens a titled terminal tab when a display/terminal is available; `--headless` for background/tmux runs.

## Quick Start

Requirements: Python 3.11+, Git, Bash, `jq`, and at least one supported model runner CLI (OpenCode, agy or local Ollama).

```bash
./amase init ./my-project                     # scaffold .amase/ governance (schema v3) & AGENTS.md
./amase models ./my-project                   # inspect discovered/configured models
./amase models ./my-project --role builder    # resolved order for a persona
./amase config --set-prefer paid              # choose routing policy (optional)
./amase doctor --heal                         # verify environment and model routing
./amase task "Implement settings toggle"      # decompose objective into BACKLOG.md
./amase ./my-project                          # run the autonomous loop
```

### Command summary

| Command | Purpose |
|---|---|
| `amase [OPTIONS] [dir]` / `amase run [OPTIONS] [dir]` | Run the continuous autonomous loop |
| `amase status [dir]` | Project, backlog, worktree and routed-model status |
| `amase init [dir]` | Scaffold `.amase/` governance (schema v3) and `AGENTS.md` |
| `amase doctor [dir] [--heal]` | Check Git, Python, runner CLIs, API keys and routing |
| `amase models [dir]` | List/filter discovered or configured models (`--tier`, `--provider`, `--role`, `--json`, `--refresh`) |
| `amase config [options]` | View/modify `.amase/config.json` |
| `amase task [--dry-run] <goal>` | Decompose an objective into `BACKLOG.md` slices (Project Manager persona) |
| `amase reorder [dir] [--dry-run]` | Reorder active backlog tasks |
| `amase research [options] [query]` | Read-only Researcher brief (`<2KB`) |
| `amase sentinel [dir]` / `amase review [dir]` | Security and code-quality audits against a diff |
| `amase scout [options]` | Discovery persona proposing `TASK-XX` slices |
| `amase defer <cmd>` | Manage `DEFER-XX` entries (`add`, `list`, `promote`, `check`) |
| `amase parallel [dir]` | Dispatch non-conflicting tasks in parallel worktrees |
| `amase abort <task_id> [dir]` | Remove worktree, prune branch, reset task state |
| `amase release [mode]` | Bump SemVer, promote `CHANGELOG.md`, commit and tag |
| `amase stats [dir]` / `amase incidents` | Telemetry, token/cost stats and engine incident registry |
| `amase ui-check <url>` | Headless UI layout, asset and console validator |
| `amase test-wiring [dir]` | End-to-end dry-run of worktree, hooks and settlement |

Loop options: `--headless` / `--no-gui`, `--pro`, `--once` (`-1` / `step`), `--no-inhibit`, `--no-release` (deprecated), `-h` / `--help`, `-v` / `--version`.

Config flags: `--show`, `--routing`, `--mode` / `--set-mode`, `--concurrency` / `--set-concurrency`, `--set-prefer`, `--set-allow-tiers`, `--set-allow-providers`, `--set-max-cost`, `--set-role-models`, `--validate`, `--discovery`.

Configuration highlights: `schema_version` 3 is required; routing policy (`routing.prefer`, `allow_tiers`, `allow_providers`, `allow_fallbacks`, `max_cost_per_task_usd`), model metadata overrides, and explicit `persona_routing` lists per role with optional `#effort` variants. Full tables and examples: [`docs/CLI.md`](docs/CLI.md).

## Architecture

```mermaid
flowchart TD
    Backlog["BACKLOG.md / amase task"] --> PM["Project Manager persona<br/>decompose into TASK slices"]
    PM --> Dispatch["dispatch-worker.sh"]
    Dispatch --> Route["model_registry.py<br/>persona routing + fallback + quota"]
    Route --> Worktree["Isolated git worktree<br/>.worktrees/TASK-ID"]
    Worktree --> Builder["Builder persona<br/>scoped implementation"]
    Builder --> Gate{"Test gate + diff audit"}
    Gate -- fail --> Builder
    Gate -- pass --> Settle["settle-task.sh<br/>merge · backlog update · prune"]
    Settle --> Telemetry["Telemetry / stats / incidents"]
    Settle --> Next["Next task or explicit release"]
```

Host scripts (`scripts/run-task.sh`, `dispatch-worker.sh`, `settle-task.sh`, `outline-ast.py`, `model_registry.py`, `telemetry.py`) handle worktree lifecycle, AST extraction, prompt assembly, routing and settlement at zero LLM tokens.

## Design decisions

- **Verification over prose:** an agent cannot mark a task done without deterministic test exit code 0 and a clean diff audit.
- **Isolation by default:** worktrees keep autonomous loops away from active branches.
- **No hardcoded provider:** routing is policy-driven and survives runner/model changes; quota cooldowns prevent one exhausted model from breaking sibling models.
- **Human-on-the-loop:** releases are explicit; incident reporting feeds follow-up tasks instead of silently retrying forever.
- **Bounded autonomy:** scope files, diff budgets and compaction rules keep the loop inspectable and reviewable.

More detail, trade-offs and limitations: [`docs/CASE_STUDY.md`](docs/CASE_STUDY.md).

## Repository layout

```text
amase                  # CLI entrypoint (Bash)
scripts/               # Python/Bash orchestration, routing, telemetry, UI validation
personas/              # persona specifications (builder, pm, reviewer, sentinel, ...)
prompts/               # shared token-diet and design directives
tests/                 # Python unittest suite (450+ tests)
docs/                  # CLI reference, case study, tool registry
.amase/                # governance files for this repository itself
```

## Testing

```bash
./.amase/test-gate.sh
```

Runs syntax/compile checks, prompt-budget checks, tool self-tests, the Python unit test suite and wiring dry-runs. The GitHub Actions workflow runs the same Python unit tests on push/PR.

## Documentation

- [`docs/CLI.md`](docs/CLI.md) — full command, persona and `.amase/config.json` reference
- [`docs/CASE_STUDY.md`](docs/CASE_STUDY.md) — problem, architecture, trade-offs, failure modes and limitations
- [`docs/OPEN_SOURCE_TOOL_REGISTRY.md`](docs/OPEN_SOURCE_TOOL_REGISTRY.md) — prior art and references

## Status and limitations

AMASE is an early-stage, local-first developer tool (first public release November 2026). It depends on external runner CLIs/API keys, terminal-tab integration is Linux-centric (with headless mode for other environments), and it has no hosted UI or external adoption metrics yet. It is provided as an engineering reference and CLI, not as a SaaS product.

## License

MIT — see [LICENSE](LICENSE).
