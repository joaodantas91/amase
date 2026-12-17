# Autonomous Multi-Agent Swarm Orchestrator (AMASE)

A unified CLI for orchestrating autonomous AI fleets with isolated Git worktrees, pre-commit sandboxing, and a provider-agnostic routed model fleet.

---

## Overview

- **Isolated worktree execution**: Each task runs on an isolated branch/worktree (`.worktrees/<TASK-ID>`), never polluting `main`.
- **Pre-commit sandboxing**: Executable hooks block forbidden files (`package.json`, `.amase/scope.md`) and patterns (`as any`, `@ts-ignore`).
- **Provider- and runner-agnostic models**: `scripts/model_registry.py` discovers available models from installed runners (OpenCode, agy, local Ollama), overlays your declared metadata, and resolves per-persona candidates from an explicit routing policy. No provider is hardcoded as "pro" and no single runner is required.
- **Explicit routing policy**: Choose `free`, `local`, `paid`, or `balanced` preferences, allowed tiers, fallback behavior, cost limits, and per-role model lists in `.amase/config.json`.
- **Token-diet governance**: Strict scope boundaries via `.amase/scope.md`, local AST symbol extraction (`scripts/outline-ast.py`), and 0-token host offloading.
- **Automatic settlement & release**: Test gate → diff audit → merge → backlog update → worktree prune → SemVer release.
- **Sleep inhibition**: Automatically engages `systemd-inhibit` on Linux during autonomous loops (bypass with `--no-inhibit`).

---

## Quick Start

```bash
amase init ./my-project                     # 1. Scaffold .amase/ governance (schema v3) & AGENTS.md
amase models ./my-project                   # 2. Inspect discovered/configured models
amase config --set-prefer paid              # 3. Select a routing policy (optional)
amase doctor --heal                         # 4. Verify environment and model routing
amase task "Implement settings toggle"      # 5. Decompose objective into BACKLOG.md
amase ./my-project                          # 6. Run the autonomous loop
```

---

## CLI Command Reference

### Core Commands

| Command | Description |
|---|---|
| `amase [OPTIONS] [dir]` | Run continuous autonomous loop on target repository |
| `amase run [OPTIONS] [dir]` | Explicit alias for running the autonomous loop |
| `amase status [dir]` | Show unified project, backlog, worktree, and routed model status |
| `amase init [dir]` | Scaffold `.amase/` (`scope.md`, `discovery.md`, `config.json`, `test-gate.sh`) and `AGENTS.md` |
| `amase doctor [dir] [--heal]` | Check Git, Python, runner CLIs, API keys, governance, and model routing; `--heal` repairs missing v3 files |
| `amase models [dir] [options]` | List discovered/configured models with runner, tier, source and availability (`--json`, `--refresh`) |
| `amase task [--dry-run] <goal>` | Decompose objective via Project Manager into `BACKLOG.md` |
| `amase reorder [dir] [--dry-run]` | Reorder active `BACKLOG.md` tasks by priority and dependencies |
| `amase research [options] [query]` | Run read-only Researcher brief (`<2KB`) on codebase & dependencies |
| `amase sentinel [dir] [options]` | Run Sentinel security audit against git diff (`--base`, `--dry-run`, `--apply`) |
| `amase review [dir] [options]` | Run Reviewer code quality audit against git diff (`--base`, `--files`, `--json`) |
| `amase scout [options]` | Run Scout discovery persona to propose `TASK-XX` slices (`--dry-run`, `--apply`) |
| `amase defer <cmd> [options]` | Manage `DEFER-XX` items in `.amase/discovery.md` (`add`, `list`, `promote`, `check`) |
| `amase parallel [dir] [opts]` | Dispatch non-conflicting tasks concurrently in parallel worktrees (`--dry-run`, `--max-parallel N`) |
| `amase abort <task_id> [dir]` | Unmount worktree (`git worktree remove --force`), prune branch, and reset task state |
| `amase release [mode] [options]` | Bump SemVer version, promote `CHANGELOG.md`, commit, and tag (`auto\|patch\|minor\|major`) |
| `amase config [options]` | View or modify `.amase/config.json` settings |
| `amase stats [dir]` | Display telemetry ledger (roles, models, token counts, durations) |
| `amase incidents [options]` | Inspect global engine incident registry (`~/.amase/engine_issues.jsonl`) |
| `amase ui-check <url>` | Headless UI layout, asset, and console error validator (`--viewport WxH`, `--json`) |
| `amase test-wiring [dir]` | End-to-end simulation of worktree, AST extraction, hooks, and settlement |

### Loop Options

| Flag | Description |
|---|---|
| `--headless`, `--no-gui` | Run workers in background without opening terminal tabs |
| `--pro` | Prefer paid models for this run (`routing.prefer` override) |
| `--once`, `-1`, `step` | Execute a single task and exit cleanly |
| `--no-inhibit` | Bypass `systemd-inhibit` sleep inhibition lock |
| `--no-release` | Skip automatic SemVer release at the end of the backlog loop |
| `-h`, `--help` | Display help menu |
| `-v`, `--version` | Display AMASE version |

### `amase config` Flags

| Flag | Description |
|---|---|
| `--show` | Display full `.amase/config.json` |
| `--routing` | Display `routing` policy block as JSON |
| `--mode` / `--set-mode <mode>` | Show or set mode (`autonomous`, `manual`, or `interactive`) |
| `--concurrency` / `--set-concurrency <mode>` | Show or set concurrency (`sequential` or `parallel`) |
| `--set-prefer <free\|local\|paid\|balanced>` | Set routing preference and its default allowed tier order |
| `--set-allow-tiers <free,local,paid,unknown>` | Restrict auto-fallback tiers explicitly |
| `--set-max-cost <usd\|null>` | Set optional per-task cost ceiling metadata |
| `--set-role-models <role> <comma-separated-ids>` | Set explicit ordered model list for a persona role |
| `--validate` | Validate configured models against live discovery |
| `--discovery` | Show discovery enabled status |

### `amase defer` Subcommands

| Subcommand | Description |
|---|---|
| `add <title> [--paths ...] [--reason ...]` | Add a `[DEFERRED]` `DEFER-XX` entry and blocked path globs to `.amase/discovery.md` |
| `list [--all] [--json]` | List active deferred items (`--all` includes `[PROMOTED]`) |
| `promote <DEFER-XX>` | Promote a deferred item to `[PROPOSED]` |
| `check <path>` | Exit non-zero if `<path>` is blocked by `.amase/scope.md` or active `DEFER-XX` items |

---

## Personas

AMASE coordinates specialized personas defined in `personas/`:

| Persona | Spec | Role |
|---|---|---|
| **Builder** | `personas/builder.md` | Executes atomic vertical-slice tasks inside `.worktrees/<TASK-ID>` |
| **Project Manager** | `personas/pm.md` | Decomposes objectives into atomic `BACKLOG.md` slices (`amase task`) |
| **Researcher** | `personas/researcher.md` | Produces `<2KB` read-only architecture and dependency briefs (`amase research`) |
| **Scout** | `personas/scout.md` | Discovers follow-up slices and ingests pending engine incidents |
| **Sentinel** | `personas/sentinel.md` | Audits post-merge diffs for security risks and scope violations |
| **Designer** | `personas/designer.md` | Reviews UI/UX components, design tokens, and visual layout findings |
| **Reviewer** | `personas/reviewer.md` | Reviews changes for correctness, type safety, and adherence to scope |
| **Coordinator** | `personas/coordinator.md` | Oversees swarm orchestration, settlement, and backlog progression |

---

## Configuration (`.amase/config.json`)

Schema v3 is required. Existing v2 configs fail hard with backup/migration guidance; AMASE does not auto-migrate v2.

```json
{
  "schema_version": 3,
  "mode": "autonomous",
  "concurrency": "sequential",
  "routing": {
    "prefer": "paid",
    "allow_tiers": ["paid", "free", "local"],
    "allow_fallbacks": true,
    "max_cost_per_task_usd": null
  },
  "models": {
    "opencode-go/deepseek-v4.1-flash": {
      "runner": "opencode",
      "provider": "opencode-go",
      "tier": "paid",
      "cost": { "input": 0.15, "output": 0.60 },
      "capabilities": ["coding", "tools"]
    }
  },
  "persona_routing": {
    "builder": ["opencode-go/deepseek-v4.1-flash"],
    "pm": ["opencode-go/deepseek-v4.1-flash"],
    "scout": ["opencode-go/deepseek-v4.1-flash"],
    "sentinel": ["opencode-go/deepseek-v4.1-flash"],
    "designer": ["opencode-go/deepseek-v4.1-flash"],
    "reviewer": ["opencode-go/deepseek-v4.1-flash"],
    "researcher": ["opencode-go/deepseek-v4.1-flash"]
  },
  "ui": { "builder_visible_tab": true, "target_url": "" },
  "discovery": { "enabled": true, "max_slices": 2 }
}
```

- `schema_version`: must be `3`; older schemas abort with backup instructions.
- `routing.prefer`: `free`, `local`, `paid`, or `balanced`; sets default tier order for auto-fallback.
- `routing.allow_tiers`: optional explicit tier allow/order list (`free`, `local`, `paid`, `unknown`).
- `routing.allow_fallbacks`: append policy-allowed discovered models after explicit persona lists.
- `models`: optional metadata overrides (runner, provider, tier, cost, capabilities, local) per model ID.
- `persona_routing`: explicit ordered candidate model IDs per persona role; explicit entries always run first.
- Discovery adapters scan available runners/services: OpenCode (`opencode models`), agy (`agy models`), Ollama (`/api/tags`), plus configured metadata.

---

## Architecture & Verification

- **Token Efficiency**: Host scripts handle Git worktrees (`scripts/run-task.sh`), AST extraction (`scripts/outline-ast.py`), prompt assembly (`scripts/generate-agent.sh`), model discovery/routing (`scripts/model_registry.py`), quota cooldowns (`scripts/quota_manager.py`), and settlement (`scripts/settle-task.sh`) at 0 LLM tokens.
- **Quota Safety**: Model-level cooldown caches prevent one exhausted model from poisoning sibling models; provider-wide cooldowns are explicit.
- **Self-Improvement Loop**: External runs log tool failures via `scripts/engine_incident.py` to `~/.amase/engine_issues.jsonl`; `scripts/scout.py` ingests them as `TASK-ENG-XX` slices in the orchestrator repo.
- **UI Validation & MCP**: `scripts/ui_validator.py` powers `amase ui-check`, and `scripts/ui_mcp_server.py` exposes `validate_ui` over stdio for MCP-compatible IDEs.
- **Verify & Commit**: Run `.amase/test-gate.sh` before committing; the pre-commit hook enforces test gates and blocks forbidden files/patterns.

---

## License

Licensed under the [MIT License](LICENSE).
