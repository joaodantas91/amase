# Autonomous Multi-Agent Swarm Orchestrator (AMASE)

A unified CLI for orchestrating autonomous AI fleets with isolated Git worktrees, pre-commit sandboxing, and configurable free (`$0`) or Pro model tiers.

---

## Overview

- **Isolated worktree execution**: Each task runs on an isolated branch/worktree (`.worktrees/<TASK-ID>`), never polluting `main`.
- **Pre-commit sandboxing**: Executable hooks block forbidden files (`package.json`, `.amase/scope.md`) and patterns (`as any`, `@ts-ignore`).
- **Dual-tier model fleet**: Supports `$0` free-tier models (direct free-fleet provider routing via OpenCode CLI / API keys) and `pro` tier (`agy` Pro models via `--pro` or `model_tier: "pro"`).
- **Token-diet governance**: Strict scope boundaries via `.amase/scope.md`, local AST symbol extraction (`scripts/outline-ast.py`), and 0-token host offloading.
- **Automatic settlement & release**: Test gate → diff audit → merge → backlog update → worktree prune → SemVer release.
- **Sleep inhibition**: Automatically engages `systemd-inhibit` on Linux during autonomous loops (bypass with `--no-inhibit`).

---

## Quick Start

```bash
amase init ./my-project                     # 1. Scaffold .amase/ governance & AGENTS.md
cp .env.example .env                        # 2. Add free-fleet API keys (NVIDIA NIM, Groq, OpenRouter, Kilo, Mistral, OpenCode Zen)
amase doctor --heal                         # 3. Verify environment and heal missing governance files
amase task "Implement settings toggle"      # 4. Decompose objective into BACKLOG.md
amase ./my-project                          # 5. Run the autonomous loop
```

---

## CLI Command Reference

### Core Commands

| Command | Description |
|---|---|
| `amase [OPTIONS] [dir]` | Run continuous autonomous loop on target repository |
| `amase run [OPTIONS] [dir]` | Explicit alias for running the autonomous loop |
| `amase status [dir]` | Show unified project, backlog, worktree, and model fleet status |
| `amase init [dir]` | Scaffold `.amase/` (`scope.md`, `discovery.md`, `config.json`, `test-gate.sh`) and `AGENTS.md` |
| `amase doctor [dir] [--heal]` | Check Git, Python 3.10+, Node/Bun, OpenCode CLI, Ptyxis, and API keys; `--heal` repairs governance |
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
| `amase stats [dir]` | Display telemetry ledger (roles, models, token counts, durations, `$0` cost) |
| `amase incidents [options]` | Inspect global engine incident registry (`~/.amase/engine_issues.jsonl`) |
| `amase ui-check <url>` | Headless UI layout, asset, and console error validator (`--viewport WxH`, `--json`) |
| `amase test-wiring [dir]` | End-to-end simulation of worktree, AST extraction, hooks, and settlement |

### Loop Options

| Flag | Description |
|---|---|
| `--headless`, `--no-gui` | Run workers in background without opening terminal tabs |
| `--pro` | Force Pro AI model tier (`agy` Pro models) |
| `--once`, `-1`, `step` | Execute a single task and exit cleanly |
| `--no-inhibit` | Bypass `systemd-inhibit` sleep inhibition lock |
| `--no-release` | Skip automatic SemVer release at the end of the backlog loop |
| `-h`, `--help` | Display help menu |
| `-v`, `--version` | Display AMASE version |

### `amase config` Flags

| Flag | Description |
|---|---|
| `--show` | Display full `.amase/config.json` |
| `--mode` / `--set-mode <mode>` | Show or set mode (`autonomous`, `manual`, or `interactive`) |
| `--concurrency` / `--set-concurrency <mode>` | Show or set concurrency (`sequential` or `parallel`) |
| `--model-tier` / `--set-tier <tier>` | Show or set model tier (`free` or `pro`) |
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

```json
{
  "schema_version": 2,
  "mode": "autonomous",
  "concurrency": "sequential",
  "model_tier": "free",
  "discovery": { "enabled": false, "max_slices": 2 },
  "ui": {
    "builder_visible_tab": true,
    "sentinel_visible_tab": true,
    "headless_analyzers": false,
    "target_url": ""
  },
  "persona_routing": {
    "builder": ["nvidia/nvidia/nemotron-3.5-lightning-30b-a3b", "openrouter/openrouter/free"],
    "pm": ["groq/openai/gpt-oss-120b"],
    "scout": ["groq/openai/gpt-oss-120b"],
    "sentinel": ["nvidia/nvidia/nemotron-3.5-lightning-30b-a3b"],
    "designer": ["groq/openai/gpt-oss-120b"]
  }
}
```

- `schema_version`: Configuration schema version (`2`).
- `mode`: `manual` (halts on empty `BACKLOG.md`), `autonomous` (continuous loop), or `interactive`.
- `concurrency`: `sequential` (single-worker) or `parallel` (disjoint worktrees).
- `model_tier`: `free` (`$0` direct free-fleet routing) or `pro` (`agy` Pro models).
- `discovery`: Auto-expands backlog via Scout when `<3` tasks remain in `autonomous` mode.
- `ui`: Controls visible terminal tabs, headless analyzers, and optional `target_url` for `amase ui-check`.
- `persona_routing`: Ordered fallback model lists per persona (`builder`, `pm`, `scout`, `sentinel`, `designer`).

---

## Architecture & Verification

- **Token Efficiency**: Host scripts handle Git worktrees (`scripts/run-task.sh`), AST extraction (`scripts/outline-ast.py`), prompt assembly (`scripts/generate-agent.sh`), fleet routing (`scripts/fleet.py`, `scripts/quota_manager.py`), and settlement (`scripts/settle-task.sh`) at 0 LLM tokens.
- **Self-Improvement Loop**: External runs log tool failures via `scripts/engine_incident.py` to `~/.amase/engine_issues.jsonl`; `scripts/scout.py` ingests them as `TASK-ENG-XX` slices in the orchestrator repo.
- **UI Validation & MCP**: `scripts/ui_validator.py` powers `amase ui-check`, and `scripts/ui_mcp_server.py` exposes `validate_ui` over stdio for MCP-compatible IDEs.
- **Verify & Commit**: Run `.amase/test-gate.sh` before committing; the pre-commit hook enforces test gates and blocks forbidden files/patterns.

---

## License

Licensed under the [MIT License](LICENSE).
