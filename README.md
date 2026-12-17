# Autonomous Multi-Agent Swarm Orchestrator (AMASE)

A unified CLI for orchestrating autonomous AI fleets with isolated Git worktrees, pre-commit sandboxing, and a provider-agnostic routed model fleet.

---

## Overview

- **Isolated worktree execution**: Each task runs on an isolated branch/worktree (`.worktrees/<TASK-ID>`), never polluting `main`.
- **Pre-commit sandboxing**: Executable hooks block forbidden files (`package.json`, `.amase/scope.md`) and patterns (`as any`, `@ts-ignore`).
- **Provider- and runner-agnostic models**: `scripts/model_registry.py` discovers available models + metadata from installed runners (OpenCode API/CLI, agy, local Ollama), overlays your declared overrides, and resolves per-persona candidates from an explicit routing policy. No provider is hardcoded as "pro" and no single runner is required.
- **Free/paid awareness and efforts**: model cost metadata classifies free vs paid, paid fallbacks sort cheapest-first, and OpenCode effort variants (`provider/model#effort`) are validated and listed.
- **Explicit routing policy**: Choose `free`, `local`, `paid`, or `balanced` preferences, allowed tiers, fallback behavior, cost limits, and per-role model lists in `.amase/config.json`.
- **Token-diet governance**: Strict scope boundaries via `.amase/scope.md`, local AST symbol extraction (`scripts/outline-ast.py`), and 0-token host offloading.
- **Automatic settlement & explicit release**: Test gate → diff audit → merge → backlog update → worktree prune. Releases are explicit via `amase release`.
- **Sleep inhibition**: Automatically engages `systemd-inhibit` on Linux during autonomous loops (bypass with `--no-inhibit`).
- **Worker UI safety**: when `ui.builder_visible_tab` is true (default) and a terminal/display is available, each worker opens one titled terminal tab (also from AI orchestrator calls), shows progress, and auto-closes on completion. Set `ui.builder_visible_tab: false` or run `amase --headless` for headless/tmux mode; `AMASE_GUI_TAB=0/1` overrides.

---

## Quick Start

```bash
amase init ./my-project                     # 1. Scaffold .amase/ governance (schema v3) & AGENTS.md
amase models ./my-project                   # 2. Inspect discovered/configured models
amase models ./my-project --role builder    #    See resolved order for a persona
amase models ./my-project --provider opencode-go --tier paid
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
| `amase models [dir] [options]` | List/filter models with runner, tier, source, cost, context, and efforts (`--tier`, `--provider`, `--role`, `--json`, `--refresh`) |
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
| `--no-release` | Deprecated no-op; releases are explicit via `amase release` |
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
| `--set-allow-providers <comma>` | Restrict auto-fallback discovery to provider IDs |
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
    "allow_providers": ["opencode-go", "opencode"],
    "allow_fallbacks": true,
    "max_cost_per_task_usd": null
  },
  "models": {
    "opencode-go/deepseek-v4.1-flash": {
      "runner": "opencode",
      "provider": "opencode-go",
      "tier": "paid",
      "cost": { "input": 0.15, "output": 0.60 },
      "capabilities": ["coding", "tools"],
      "variants": ["low", "high", "max"]
    }
  },
  "persona_routing": {
    "builder": ["opencode-go/deepseek-v4.1-flash#high", "opencode-go/glm-5.3-flash#high"],
    "pm": ["opencode-go/deepseek-v4-pro#high", "opencode-go/deepseek-v4.1-flash#high"],
    "scout": ["opencode-go/deepseek-v4.1-flash#low", "opencode-go/subq-savant-1.4-free#low"],
    "sentinel": ["opencode-go/claude-haiku-5-5#high", "opencode-go/deepseek-v4.1-flash#high"],
    "designer": ["opencode-go/gpt-6-luna#high", "opencode-go/deepseek-v4.1-flash#high"],
    "reviewer": ["opencode-go/claude-haiku-5-5#high", "opencode-go/deepseek-v4.1-flash#high"],
    "researcher": ["opencode-go/deepseek-v4.1-flash#low", "opencode-go/subq-savant-1.4-free#low"]
  },
  "ui": { "builder_visible_tab": true, "target_url": "" },
  "discovery": { "enabled": true, "max_slices": 2 }
}
```

- `schema_version`: must be `3`; older schemas abort with backup instructions.
- `routing.prefer`: `free`, `local`, `paid`, or `balanced`; sets default tier order for auto-fallback.
- `routing.allow_tiers`: optional explicit tier allow/order list (`free`, `local`, `paid`, `unknown`).
- `routing.allow_providers`: optional provider allowlist for auto-fallback discovery (explicit persona entries are unaffected).
- `routing.allow_fallbacks`: append policy-allowed discovered models after explicit persona lists.
- `models`: optional metadata overrides (runner, provider, tier, cost, capabilities, context, variants/efforts, local) per model ID.
- Model IDs may include an effort variant: `provider/model#effort` (e.g. `opencode-go/deepseek-v4.1-flash#high`, `#low`, `#medium`, `#xhigh`, `#max`; exact options depend on the model). Effort variants are validated against discovered metadata.
- `persona_routing`: explicit ordered candidate model IDs per persona role; explicit entries always run first. Mix roles by strength/cost: stronger coding model + high effort for builder, planning model for PM, low-effort/cheap or free models for scouting/research, cheap audit models for reviewer/sentinel.
- Discovery adapters scan available runners/services: OpenCode (`opencode models`), agy (`agy models`), Ollama (`/api/tags`), plus configured metadata.

### How Pro/Free and Efforts Are Selected

1. **Explicit first:** `persona_routing[role]` entries run in order; entries may include `#effort`.
2. **Policy fallbacks:** if `routing.allow_fallbacks` is true, available discovered models from `routing.allow_tiers` are appended. `routing.prefer` picks the default tier order (`free`, `local`, `paid`, `balanced`); `--pro` overrides to `paid` for one run.
3. **Free vs paid:** explicit metadata `tier` wins; otherwise zero input/output cost metadata or `-free` IDs are free, positive cost metadata is paid. Paid fallbacks are sorted by lowest `input + output` cost first. Discovered non-tool models (e.g. guards/extractors) are skipped unless explicitly configured.
4. **Local models:** Ollama models require opt-in via `allow_local_llm: true` in config or `AMASE_ALLOW_LOCAL_LLM=1`. Use `routing.allow_providers` to keep auto-fallback inside chosen providers (e.g. `opencode-go`, `opencode`).
5. **Inspect choices:** `amase models --role builder` shows expansion order; `amase models --provider opencode-go --tier paid` shows efforts and costs; `amase models --provider opencode --tier free` shows free OpenCode models.

Examples:
```bash
# Standard paid model with explicit effort, free fallback allowed
amase config --set-role-models builder opencode-go/deepseek-v4.1-flash#high,opencode/deepseek-v4.1-flash-free
# Cheap-first paid fallback pool, then free
amase config --set-prefer paid
amase config --set-allow-tiers paid,free
# Force free-only routing for a run (no paid fallback)
amase config --set-prefer free
```

Settlement records estimated USD cost from model pricing metadata (0 when unknown); `amase stats` backfills/display costs per task and role.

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
