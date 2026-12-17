# AMASE Backlog Archive

Archived completed tasks from BACKLOG.md.
Maintained autonomously to keep active task context dense and under token budgets.

---

## Archived Tasks

- [x] **TASK-01: Deterministic One-Click Settlement Script (scripts/settle-task.sh)**
  - **Goal:** Create `scripts/settle-task.sh` that automates task verification (`.amase/test-gate.sh`), forbidden file auditing (`git diff`), fast-forward/clean merge into `main`, marking `[x]` in `BACKLOG.md`, and pruning the worktree.
  - **Files:** `scripts/settle-task.sh`, `amase`.
  - **Criteria:** Script runs with `--repo <path> --task <task-id>`, verifies exit code 0, merges cleanly, deletes worktree, and passes `.amase/test-gate.sh`.

- [x] **TASK-02: Pre-Commit Sandboxing Hook for Worker Worktrees**
  - **Goal:** In `scripts/run-task.sh`, inject an executable `.git/hooks/pre-commit` into the created worktree that rejects any commit touching forbidden files (`package.json`, `.amase/scope.md`) or adding `as any` / `@ts-ignore`.
  - **Files:** `scripts/run-task.sh`.
  - **Criteria:** Prevents workers from committing forbidden files, saving tokens and round-trips.

- [x] **TASK-03: Universal 'amase init' Project Scaffolder**
  - **Goal:** Add an `init` subcommand to the `amase` CLI (`amase init [dir]`) that auto-detects project type (Node, Python, Rust, Go) and generates `.amase/scope.md`, `.amase/discovery.md`, and `.amase/test-gate.sh` automatically.
  - **Files:** `amase`, `scripts/init-project.sh`.
  - **Criteria:** Running `amase init` on a new project creates standard boundaries and passes test gate.

- [x] **TASK-04: Token Diet Telemetry & Model Performance Ledger**
  - **Goal:** Add execution telemetry logging in `dispatch-worker.sh` and `settle-task.sh` writing to `.amase/telemetry.jsonl` (records task_id, model, duration_seconds, attempts, commit_hash, cost: 0.00).
  - **Files:** `scripts/dispatch-worker.sh`, `scripts/settle-task.sh`.
  - **Criteria:** Telemetry is written automatically upon task settlement.

- [x] **TASK-05: Open-Source Tool Ingestion for Token Reduction & AST Symbol Indexing**
  - **Goal:** Scout, benchmark, and integrate open-source CLI utilities to drastically cut LLM token consumption in worker tasks.
  - **Candidates:** AST outline extractors (`tree-sitter`, `ctags`), token-minified packing (`repomix`), and prompt compression wrappers (`llm-compressor`, `selective-context`).
  - **Files:** `scripts/run-task.sh`, `docs/OPEN_SOURCE_TOOL_REGISTRY.md` (plus removed legacy scout-tools script).
  - **Criteria:** Produces a verified registry of $0/open-source tools that can reduce input context by at least 40% before dispatching child workers.

- [x] **TASK-06: Inject AST Symbol Outlines into generate-agent.sh Prompt Envelope**
  - **Goal:** Update `scripts/generate-agent.sh` to call `scripts/outline-ast.py` on the target repository and embed a compact symbol map into `.amase-rules.md`.
  - **Files:** `scripts/generate-agent.sh`.
  - **Criteria:** Child workers receive an accurate AST outline map, cutting read requests by >60%; passes `.amase/test-gate.sh`.

- [x] **TASK-07: Real-Time Telemetry CLI Summary (amase stats)**
  - **Goal:** Add `amase stats [dir]` command to the CLI that reads `.amase/telemetry.jsonl` and renders a clean summary table of completed tasks, models used, durations, and $0 cost.
  - **Files:** `amase`, `scripts/stats.py`.
  - **Criteria:** Running `amase stats` outputs formatted ledger table; passes `.amase/test-gate.sh`.

- [x] **TASK-08: Automatic Linter & Shellcheck Gate in test-gate.sh**
  - **Goal:** Enhance `.amase/test-gate.sh` to run `shellcheck` on bash scripts and syntax formatting checks on Python scripts, catching bash pitfalls automatically before settlement.
  - **Files:** `.amase/test-gate.sh`.
  - **Criteria:** Linter runs during test gate; clean exit code 0.

- [x] **TASK-09: Pipeline Dry-Run Simulator (amase test-wiring)**
  - **Goal:** Add `amase test-wiring` subcommand that tests worktree creation, agent directive generation, git hooks, and settlement cleanup end-to-end without spending model calls.
  - **Files:** `amase`, `scripts/test-wiring.sh`.
  - **Criteria:** Verifies complete orchestrator mechanics in <2 seconds.

- [x] **TASK-10: Token-Pruned Context Injection via AST Symbol Filter**
  - **Goal:** Enhance `scripts/outline-ast.py` with an `--include-symbols-only` flag that produces a minified context skeleton containing only relevant function signatures and interface contracts for specific target files, reducing worker prompt tokens by another 30%.
  - **Files:** `scripts/outline-ast.py`, `scripts/generate-agent.sh`.
  - **Criteria:** Generates symbol skeleton; passes `.amase/test-gate.sh`.

- [x] **TASK-11: Automatic Sentinel Remediation Injection Hook**
  - **Goal:** In `scripts/settle-task.sh`, integrate `scripts/sentinel.py` as an automatic post-merge security gate. If Sentinel reports `[CRITICAL]` or `[HIGH]` vulnerabilities, automatically prepend `TASK-SEC-01` to `BACKLOG.md`.
  - **Files:** `scripts/settle-task.sh`.
  - **Criteria:** Post-merge hook catches simulated vulnerability and writes task to backlog; passes test gate.

- [x] **TASK-12: Enhance outline-ast.py with --target-files pattern filtering**
  - **Goal:** Add a `--target-files` flag to `scripts/outline-ast.py` that accepts comma-separated glob patterns, allowing selective symbol extraction for specific file sets (e.g., only `src/` or only `*.svelte`), reducing worker prompt tokens by targeting only relevant files.
  - **Files:** `scripts/outline-ast.py`.
  - **Criteria:** `--target-files` flag parses glob patterns and filters `iter_files()` output; passes `.amase/test-gate.sh`; generates symbol skeleton for filtered files only.

- [x] **TASK-13: Extend sentinel invariant detection in settle-task.sh**
  - **Goal:** Enhance `scripts/settle-task.sh` post-merge sentinel hook to also detect common invariant violations (`as any`, `@ts-ignore`, raw hex colors in Svelte/WXT) and automatically prepend `TASK-INV-01` to `BACKLOG.md` for remediation.
  - **Files:** `scripts/settle-task.sh`.
  - **Criteria:** Post-merge hook detects invariant patterns in git diff and writes `TASK-INV-01` task to BACKLOG.md; passes `.amase/test-gate.sh`.

- [x] **TASK-14: Fix `--target-files` glob parsing in `scripts/outline-ast.py`**
  - **Goal:** Split comma-separated glob patterns and match them against file paths in `iter_files()` so `--target-files` filters correctly and reduces worker prompt tokens.
  - **Files:** `scripts/outline-ast.py`.
  - **Criteria:** `python3 scripts/outline-ast.py . --target-files 'scripts/*.py'` outputs only `scripts/*.py` files and exits 0; `.amase/test-gate.sh` passes.

- [x] **TASK-15: Inject pre-commit hook into worktrees created by `scripts/run-task.sh`**
  - **Goal:** Add the executable pre-commit hook (blocking forbidden files and `as any`/`@ts-ignore`) to `scripts/run-task.sh`, matching the mechanical enforcement already verified in `scripts/test-wiring.sh`.
  - **Files:** `scripts/run-task.sh`.
  - **Criteria:** `bash scripts/test-wiring.sh` passes end-to-end; `.amase/test-gate.sh` passes.

- [x] **TASK-16: Context Pruner & Diff-Only Prompt Minifier**
  - **Goal:** Add a stdlib minifier that strips comments and blank lines from injected prompt rules in `generate-agent.sh`, cutting worker context 30-40%.
  - **Files:** `scripts/prune-prompt.py`, `scripts/generate-agent.sh`.
  - **Criteria:** `python3 scripts/prune-prompt.py prompts/swarm_invariants.md` exits 0 and outputs fewer bytes than input; `.amase/test-gate.sh` passes.

- [x] **TASK-17: Fix post-merge invariant audit variable scoping in settle-task.sh**
  - **Goal:** Define `BACKLOG_FILE` and `AUDIT_FILE` before the invariant check so post-merge remediation runs without unset-variable failures and detects violations per changed file type.
  - **Files:** `scripts/settle-task.sh`.
  - **Criteria:** `bash -n scripts/settle-task.sh` exits 0 and `.amase/test-gate.sh` passes.

- [x] **TASK-18: Scout Backlog-Safe Emission & Dedupe**
  - **Goal:** Add a `--sanitize` stdin filter and `--emit-tasks` mode to `scripts/scout.py` that strips progress chatter, validates the markdown block, and appends only new `TASK-XX` entries to `BACKLOG.md`; update the `amase` loop to use it instead of a raw `>>` redirect that currently dumps status text into the backlog.
  - **Files:** `scripts/scout.py`, `amase`.
  - **Criteria:** `printf 'Scout: querying...\n- [ ] **TASK-99: Sample**\n  - **Goal:** g\n' | python3 scripts/scout.py --sanitize` prints only the task block and exits 0; re-emitting an existing `TASK-99` writes nothing (no duplicate); `bash -n amase` exits 0; `.amase/test-gate.sh` passes.

- [x] **TASK-19: Portable Orchestrator Root Resolution in Persona Runners**
  - **Goal:** Replace hardcoded `/home/joao/dev/orchestrator/...` persona, skill, and Litellm paths in the persona runners and model switcher with a root derived from each script's own location so the orchestrator works from any checkout.
  - **Files:** `scripts/scout.py`, `scripts/sentinel.py`, `scripts/designer.py` (plus removed legacy model-switcher script).
  - **Criteria:** `grep -rn '/home/joao/dev/orchestrator' scripts/*.py` returns no matches (exit 1); `python3 -m py_compile scripts/scout.py scripts/sentinel.py scripts/designer.py` exits 0; `.amase/test-gate.sh` passes.

- [x] **TASK-20: Fix ORCHESTRATOR_ROOT dirname resolution in persona runners**
  - **Goal:** In `scripts/scout.py`, `scripts/sentinel.py`, and `scripts/designer.py` (and removed legacy model-switcher script), fix `ORCHESTRATOR_ROOT = os.path.dirname(SCRIPTS_DIR)` so it resolves to the repo root instead of parent directory.
  - **Files:** `scripts/scout.py`, `scripts/sentinel.py`, `scripts/designer.py`.
  - **Criteria:** `python3 -c "import os, sys; sys.path.insert(0, 'scripts'); from scout import ORCHESTRATOR_ROOT; assert os.path.exists(os.path.join(ORCHESTRATOR_ROOT, 'personas', 'scout.md'))"` exits 0; `.amase/test-gate.sh` passes.

- [x] **TASK-21: Fix Sentinel Diff Retrieval & Add Deterministic Dry-Run**
  - **Goal:** Populate diff in scripts/sentinel.py by running git -C <target> diff <base_ref> and add a --dry-run flag that prints the assembled prompt and exits 0 without calling the fleet, so Sentinel stops crashing with NameError.
  - **Files:** scripts/sentinel.py.
  - **Criteria:** python3 scripts/sentinel.py . HEAD~1 --dry-run exits 0 and stdout contains 'DIFF TO AUDIT:' with no NameError; python3 -m py_compile scripts/sentinel.py exits 0; .amase/test-gate.sh passes.

- [x] **TASK-22: Project-Level Governance Configuration (.amase/config.json) & Manual Mode Gate**
  - **Goal:** Create default  defining  ('manual' | 'autonomous'),  ('free' | 'pro'),  ('enabled': false), and  ('builder_visible_tab': true). Update [-] Error: /home/joao is not a git repository. and  to read this config. When  is 'manual' or  is false, [-] Error: /home/joao is not a git repository. halts cleanly with exit 0 when no tasks remain. Add  command.
  - **Files:** , [-] Error: /home/joao is not a git repository., .
  - **Criteria:**  prints valid JSON; when  is manual, [-] Error: /home/joao is not a git repository. exits 0 on empty queue without invoking Scout;  exits 0;  passes.

- [x] **TASK-23: User-Directed Task Planner (amase task objective)**
  - **Goal:** Add 'amase task <objective>' subcommand and 'scripts/scout.py --objective <objective>' to decompose a user prompt into 1-2 atomic vertical slice TASK-XX blocks and append them to BACKLOG.md without unprompted auto-discovery loops.
  - **Files:** amase, scripts/scout.py.
  - **Criteria:** python3 scripts/scout.py --objective "Add metrics endpoint" --dry-run outputs formatted task block to stdout and exits 0; bash -n amase exits 0; .amase/test-gate.sh passes.

- [x] **TASK-24: Update README.md to Modern CLI Architecture & Scrub Vault References**
  - **Goal:** Scrub all hardcoded private vault references (`joao-os`, `/home/joao/dev/joao-os`) from `README.md`, `scripts/scout.py`, and `scripts/designer.py` to make the repository fully portable. Rewrite `README.md` with complete documentation for the modern `amase` CLI (`init`, `config`, `task`, `stats`, `test-wiring`, and loop execution), configuration governance (`.amase/config.json`), and $0 fleet execution.
  - **Files:** `README.md`, `scripts/scout.py`, `scripts/designer.py`.
  - **Criteria:** `grep -rn 'joao-os' README.md scripts/` returns no matches (exit 1); `python3 -m py_compile scripts/scout.py scripts/designer.py` exits 0; `.amase/test-gate.sh` passes.

- [x] **TASK-25: Dedicated Visible Ptyxis Tab for Sentinel Security Audits**
  - **Goal:** Update `.amase/config.json` with `"headless_analyzers": false` and `"sentinel_visible_tab": true`. Update `scripts/settle-task.sh` to check this configuration and launch Sentinel in a visible Ptyxis terminal tab (`/usr/bin/ptyxis --tab`) displaying live audit stream to `$AUDIT_FILE`, auto-closing cleanly upon audit completion.
  - **Files:** `.amase/config.json`, `scripts/settle-task.sh`.
  - **Criteria:** `bash -n scripts/settle-task.sh` exits 0; `grep -q 'PTYXIS_BIN' scripts/settle-task.sh` exits 0; `scripts/test-wiring.sh` passes; `.amase/test-gate.sh` passes.

- [x] **TASK-26: Free Model Stall Watchdog & 120s Per-Attempt Timeout**
  - **Goal:** In `scripts/dispatch-worker.sh`, wrap each model attempt in `.amase-run.sh` with `timeout --kill-after=5s 120s` so hung sockets are immediately severed in 2 minutes. Add a 45s log inactivity watchdog in `dispatch-worker.sh` that detects zero bytes written for 45s and sends SIGKILL to force instant failover to the next fleet model.
  - **Files:** `scripts/dispatch-worker.sh`.
  - **Criteria:** `bash -n scripts/dispatch-worker.sh` exits 0; `grep -q 'timeout --kill-after' scripts/dispatch-worker.sh` exits 0; `scripts/test-wiring.sh` passes; `.amase/test-gate.sh` passes.

- [x] **TASK-27: Instant OpenCode Free-Quota Detection & Automatic Groq Direct Swap**
  - **Goal:** In `scripts/dispatch-worker.sh`, monitor `~/.local/share/opencode/log/opencode.log` to detect `"Free usage limit reached"` instantly (<1s) and SIGKILL opencode without waiting for timeouts. In `scripts/fleet.py`, add automatic stdlib `urllib.request` failover to Groq (`openai/gpt-oss-120b`) using `GROQ_API_KEY` from `.env` so child personas (Sentinel, Scout, Designer) never stall when OpenCode free pool is exhausted.
  - **Files:** `scripts/dispatch-worker.sh`, `scripts/fleet.py`.
  - **Criteria:** `python3 -c "import sys; sys.path.insert(0, 'scripts'); from fleet import query_fleet; res = query_fleet('Say test in one word'); assert len(res) > 0"` exits 0 and returns valid text; `bash -n scripts/dispatch-worker.sh` exits 0; `.amase/test-gate.sh` passes.

- [x] **TASK-28: Symlink Resolution in amase CLI Wrapper for Global PATH Execution**
  - **Goal:** Update `SCRIPT_DIR` resolution in `amase` using `readlink -f` so invoking `amase` via symlinks in `$PATH` (e.g. `~/.local/bin/amase stats`, `config`, etc.) cleanly finds orchestrator helper scripts without requiring `cd /home/joao/dev/orchestrator`.
  - **Files:** `amase`.
  - **Criteria:** `amase stats` and `amase config --show` succeed from any arbitrary directory; `bash -n amase` exits 0; `.amase/test-gate.sh` passes.

- [x] **TASK-29: Persona-Model Matrix Governance & Quota Fence Enforcement**
  - **Goal:** Codify the persona-model routing matrix in `.amase/config.json` (`persona_routing`), update `litellm-config.yaml` to route Sentinel to NVIDIA NIM (128k context) and Scout to Groq (0.1s latency), configure `dispatch-worker.sh` to read `.persona_routing.builder`, and add the quota fence rule to `.agents/skills/amase-invariants/SKILL.md`.
  - **Files:** `.amase/config.json`, `config/litellm-config.yaml`, `scripts/dispatch-worker.sh`, `.agents/skills/amase-invariants/SKILL.md`.
  - **Criteria:** `jq -e '.persona_routing.builder' .amase/config.json` exits 0; `bash -n scripts/dispatch-worker.sh` exits 0; `.amase/test-gate.sh` passes.

- [x] **TASK-30: Default Persona Model Fallbacks to Dedicated Fleet Aliases**
  - **Goal:** Update default fallback models in `scripts/sentinel.py` to `sentinel-fleet`, `scripts/scout.py` to `scout-fleet`, and `scripts/dispatch-worker.sh` to `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b`, completely eliminating hardcoded dependencies on exhausted community pools.
  - **Files:** `scripts/sentinel.py`, `scripts/scout.py`, `scripts/dispatch-worker.sh`.
  - **Criteria:** `python3 scripts/sentinel.py --dry-run . HEAD~1` exits 0; `python3 scripts/scout.py --objective "Test" --dry-run` exits 0; `bash -n scripts/dispatch-worker.sh` exits 0; `.amase/test-gate.sh` passes.

- [x] **TASK-31: Unified Multi-Persona Token Telemetry & Ledger Breakdown**
  - **Goal:** Update telemetry recording to track role-level tokens (`builder`, `sentinel`, `scout`, `coordinator`). Record `role`, `tokens_in`, `tokens_out`, and `model` in `.amase/telemetry.jsonl`. Update `scripts/stats.py` (`amase stats`) to render a role-based breakdown table summarizing tasks, tokens in/out, duration, and cost per persona.
  - **Files:** `scripts/stats.py`, `scripts/settle-task.sh`, `scripts/scout.py`, `scripts/fleet.py`.
  - **Criteria:** `amase stats` renders a multi-persona breakdown table displaying `ROLE`, `TOKENS IN`, `TOKENS OUT`, and `COST`; python3 -m py_compile scripts/stats.py exits 0; .amase/test-gate.sh passes.

- [x] **TASK-32: Failure Diagnostic Signatures & Post-Mortem Flight Recorder**
  - **Goal:** In `scripts/dispatch-worker.sh`, when an attempt fails or times out, analyze the run log to categorize the failure signature (`CONTEXT_BLOAT`, `COMPILER_ERROR`, `SOCKET_STALL`, `QUOTA_EXHAUSTED`). Write a structured post-mortem entry to `.amase/retrospectives.jsonl`.
  - **Files:** `scripts/dispatch-worker.sh`.
  - **Criteria:** A failed or timed-out worker run records a valid JSON record with failure signature and metrics to `.amase/retrospectives.jsonl`; bash -n scripts/dispatch-worker.sh exits 0; .amase/test-gate.sh passes.

- [x] **TASK-33: Adaptive Prompt Envelope & Self-Improvement Loop**
  - **Goal:** In `scripts/generate-agent.sh`, inspect past entries in `.amase/retrospectives.jsonl`. If previous tasks in this project suffered from `CONTEXT_BLOAT`, auto-restrict `outline-ast.py` to target files and inject targeted guardrail rules into `.amase-rules.md`.
  - **Files:** `scripts/generate-agent.sh`.
  - **Criteria:** `scripts/generate-agent.sh` dry-run with a simulated `CONTEXT_BLOAT` retrospective injects the restricted scope guardrail; .amase/test-gate.sh passes.

- [x] **TASK-34: Automated Failure Cleanup & Worktree Pruning (amase abort)**
  - **Goal:** Add `amase abort [task-id]` and automatic teardown in `dispatch-worker.sh` when all fleet models fail, cleanly unmounting the worktree (`git worktree remove --force`), pruning the branch, and resetting task state to `[ ]` without leaving dangling worktrees.
  - **Files:** `amase`, `scripts/dispatch-worker.sh`, `scripts/settle-task.sh`.
  - **Criteria:** `amase abort <task-id>` unmounts worktree and deletes branch; git status is 100% clean; .amase/test-gate.sh passes.

- [x] **TASK-35: Targeted Test Gate for Rapid Vertical Slice Verification**
  - **Goal:** In `scripts/settle-task.sh` and `.amase/test-gate.sh`, support `--diff-only` targeted testing: inspect modified files in the worktree git diff and execute only the corresponding test files first for fast sub-second gating before full suite verification.
  - **Files:** `scripts/settle-task.sh`, `.amase/test-gate.sh`.
  - **Criteria:** `bash .amase/test-gate.sh --diff-only` exits 0; bash -n scripts/settle-task.sh exits 0; .amase/test-gate.sh passes.

- [x] **TASK-36: AST Symbol Pre-Filter by Task Context Pattern**
  - **Goal:** In `scripts/generate-agent.sh` and `scripts/outline-ast.py`, parse file paths and symbol keywords from the task prompt and automatically filter the generated AST map so large codebases only inject symbols relevant to the active slice.
  - **Files:** `scripts/outline-ast.py`, `scripts/generate-agent.sh`.
  - **Criteria:** `python3 scripts/outline-ast.py . --filter "stats"` emits only symbols from stats-related files; .amase/test-gate.sh passes.

- [x] **TASK-37: System Health & Prerequisite Diagnostic (amase doctor)**
  - **Goal:** Add `amase doctor` command that runs comprehensive environment diagnostics (Git worktrees, Python 3.10+, Bun/Node runtime, LiteLLM daemon on :4000, OpenCode CLI, Ptyxis terminal, and API key availability) with colorized status report and auto-recovery hints.
  - **Files:** `amase`, `scripts/doctor.py`.
  - **Criteria:** `amase doctor` outputs formatted health check report and exits 0; python3 -m py_compile scripts/doctor.py exits 0; .amase/test-gate.sh passes.

- [x] **TASK-38: Safe Worktree Environment & Secret Isolation**
  - **Goal:** In `scripts/run-task.sh` and `scripts/dispatch-worker.sh`, safely symlink or replicate parent `.env` into child worker worktrees if present, while verifying `.gitignore` strictly prevents committing `.env` or leaking secrets to git history.
  - **Files:** `scripts/run-task.sh`, `scripts/dispatch-worker.sh`.
  - **Criteria:** Child worktree has access to parent environment variables without git tracking .env; bash -n scripts/run-task.sh exits 0; .amase/test-gate.sh passes.

- [x] **TASK-39: Accurate Builder Token Capture & Telemetry Backfill**
  - **Goal:** In `scripts/extract_tokens.py` (and `scripts/settle-task.sh`, `scripts/stats.py`), extract real builder token usage from OpenCode SQLite database (`~/.local/share/opencode/opencode.db`) matching session timestamp/directory with fallback heuristics, and backfill historical telemetry records so `amase stats` reports accurate builder token consumption.
  - **Files:** `scripts/extract_tokens.py`, `scripts/settle-task.sh`, `scripts/stats.py`.
  - **Criteria:** `python3 scripts/extract_tokens.py --help` exits 0; `amase stats` shows non-zero builder token usage; .amase/test-gate.sh passes.

- [x] **TASK-40: Global Engine Incident Telemetry & Orchestrator Ingestion Loop**
  - **Goal:** Create `scripts/engine_incident.py` to record orchestrator tool bugs and runtime limitations from any target project into central `~/.amase/engine_issues.jsonl`. When running inside orchestrator repo, update `scripts/scout.py` to ingest these engine incidents and autonomously generate `TASK-ENG-XX` self-healing tasks in orchestrator's `BACKLOG.md`.
  - **Files:** `scripts/engine_incident.py`, `scripts/scout.py`, `amase`.
  - **Criteria:** `python3 scripts/engine_incident.py --help` exits 0; simulated incident ingested into Scout as TASK-ENG block; .amase/test-gate.sh passes.

- [x] **TASK-41: Document Token Efficiency & Self-Improvement Architecture in README.md**
  - **Goal:** Update `README.md` with factual architecture sections detailing deterministic mechanical offloading (0-token operations, AST pre-filtering, context hygiene) and the self-improvement feedback loop (passive external incident logging to ~/.amase/engine_issues.jsonl and orchestrator self-healing ingestion).
  - **Files:** `README.md`.
  - **Criteria:** README.md contains Token Efficiency and Self-Improvement sections; .amase/test-gate.sh passes.

- [x] **TASK-42: Internal Script Reference & Architecture Catalog in README.md**
  - **Goal:** Document all host-side orchestration and mechanical offloading scripts in `README.md` (lifecycle, AST parsing, multi-persona agents, telemetry, diagnostics), detailing their exact role and 0-token footprint.
  - **Files:** `README.md`.
  - **Criteria:** README.md contains Internal Script Reference section with all active scripts; .amase/test-gate.sh passes.

- [x] **TASK-43: GitHub Models Auto-Connector in fleet.py & start-proxy.sh**
  - **Goal:** In `scripts/fleet.py` and `scripts/start-proxy.sh`, auto-detect `GITHUB_TOKEN` or `gh auth token` and automatically route free requests to GitHub Models (`github/gpt-4o-mini`, `github/meta-llama-3.3-70b-instruct`) as a zero-config, zero-dollar cloud fleet member.
  - **Files:** `scripts/fleet.py`, `scripts/start-proxy.sh`.
  - **Criteria:** `python3 -c "import scripts.fleet; print('fleet imported')"` exits 0; LiteLLM config includes github routing when token present; .amase/test-gate.sh passes.

- [x] **TASK-44: Local Ollama Fallback Engine in fleet.py & doctor.py**
  - **Goal:** In `scripts/fleet.py`, `scripts/doctor.py`, and `scripts/start-proxy.sh`, detect if local Ollama daemon is reachable on `localhost:11434`. If online, register `ollama/qwen2.5-coder:7b` (or active pulled models) into the fleet as an unlimited, 100% offline fallback tier; if offline, gracefully skip with auto-setup instructions in `amase doctor`.
  - **Files:** `scripts/fleet.py`, `scripts/doctor.py`, `scripts/start-proxy.sh`.
  - **Criteria:** `amase doctor` reports local Ollama status; `fleet.py` detects Ollama when active; .amase/test-gate.sh passes.

- [x] **TASK-45: Parallel Non-Conflicting Worktree Orchestration (amase parallel)**
  - **Goal:** In `amase`, `scripts/dispatch-worker.sh`, and `scripts/settle-task.sh`, add `amase parallel` to identify non-conflicting tasks in `BACKLOG.md` (orthogonal target files) and dispatch up to 2–3 isolated worktree workers concurrently in separate Ptyxis tabs.
  - **Files:** `amase`, `scripts/run-task.sh`, `scripts/settle-task.sh`.
  - **Criteria:** `amase parallel --dry-run` outputs non-conflicting task batches; .amase/test-gate.sh passes.

- [x] **TASK-46: Safe Parallel Execution Settings & Configuration (.amase/config.json & amase config)**
  - **Goal:** In `.amase/config.json`, `amase config`, and `scripts/init-project.sh`, decouple concurrency settings from orchestrator mode (`mode`: `"autonomous"` | `"interactive"`, `concurrency`: `"sequential"` | `"parallel"`, with default `concurrency: "sequential"`). Allow viewing and toggling via `amase config --concurrency` and `amase config --set-concurrency <sequential|parallel>`.
  - **Files:** `amase`, `scripts/init-project.sh`, `.amase/config.json`.
  - **Criteria:** Default concurrency is `"sequential"`; `amase config --concurrency` outputs current setting; `amase config --set-concurrency parallel` toggles properly; .amase/test-gate.sh passes.

- [x] **TASK-47: Provider-Sharded Fleet Load Balancer for Parallel Workers (Anti-429)**
  - **Goal:** In `scripts/parallel_dispatcher.py` and `scripts/fleet.py`, implement upstream provider sharding for concurrent workers. Assign distinct provider endpoints across workers in the same batch (e.g. Worker 1 -> Groq, Worker 2 -> NVIDIA NIM, Worker 3 -> GitHub Models / Ollama) so parallel workers never collide on provider rate limits or trigger 429 errors.
  - **Files:** `scripts/parallel_dispatcher.py`, `scripts/fleet.py`.
  - **Criteria:** `parallel_dispatcher.py` assigns unique provider targets per concurrent worker; .amase/test-gate.sh passes.

- [x] **TASK-48: Concurrent OpenCode SQLite Safety & Process Locking**
  - **Goal:** In `scripts/dispatch-worker.sh` and `scripts/doctor.py`, ensure concurrent OpenCode invocations do not corrupt or block `~/.local/share/opencode/opencode.db`. Verify SQLite WAL mode in `amase doctor` and add a lightweight non-blocking advisory lock on worker startup to serialize database initialization.
  - **Files:** `scripts/dispatch-worker.sh`, `scripts/doctor.py`.
  - **Criteria:** `amase doctor` validates SQLite WAL mode for OpenCode DB; `dispatch-worker.sh` avoids SQLite collision; .amase/test-gate.sh passes.

- [x] **TASK-49: Parallel Concurrency Loop & Invariant Rule Integration**
  - **Goal:** In `amase`, `scripts/run-task.sh`, and `.agents/skills/amase-invariants/SKILL.md`, integrate parallel concurrency into the continuous orchestrator loop. When `concurrency: "parallel"` is configured and multiple pending tasks have disjoint file targets, dispatch batch via `amase parallel`; otherwise fall back safely to standard sequential dispatch (`concurrency: "sequential"`).
  - **Files:** `amase`, `scripts/run-task.sh`, `.agents/skills/amase-invariants/SKILL.md`.
  - **Criteria:** `amase` respects `concurrency: parallel` setting in loop; .amase/test-gate.sh passes.

- [x] **TASK-50: Deterministic Headless UI Layout & Collision Inspector (scripts/ui_heuristics.js)**
  - **Goal:** Create `scripts/ui_heuristics.js`, an in-browser evaluation script executed via headless Playwright/Puppeteer. Deterministically detect horizontal viewport overflows (elements spilling out of 375px mobile or desktop viewports), bounding-box collisions/overlaps between interactive elements, and zero-size click targets without sending any images or DOM dumps to LLMs (0 tokens).
  - **Files:** `scripts/ui_heuristics.js`.
  - **Criteria:** Node evaluation test detects simulated element collisions and overflow; .amase/test-gate.sh passes.

- [x] **TASK-51: Asset & Console Failure Interceptor (scripts/ui_network_audit.py)**
  - **Goal:** Create `scripts/ui_network_audit.py` to capture failed network requests (404/500), broken `<img>` assets (`naturalWidth === 0`), and unhandled browser console errors/warnings during headless page navigation, outputting structured JSON metrics at 0 LLM tokens.
  - **Files:** `scripts/ui_network_audit.py`.
  - **Criteria:** `python3 scripts/ui_network_audit.py --help` exits 0; captures mock network/console errors; .amase/test-gate.sh passes.

- [x] **TASK-52: Compact CHISLE UI Token Condenser & CLI (amase ui-check)**
  - **Goal:** Create `scripts/ui_formatter.py` and CLI subcommand `amase ui-check <url>` integrating heuristics, network audit, and a strict <150-token markdown condenser. Formats layout overlaps and broken assets into concise, actionable selector coordinates for worker agents.
  - **Files:** `scripts/ui_formatter.py`, `scripts/ui_validator.py`, `amase`.
  - **Criteria:** `amase ui-check --help` exits 0; mock failure output is under 150 tokens; .amase/test-gate.sh passes.

- [x] **TASK-53: Universal UI Validation MCP Server (scripts/ui_mcp_server.py)**
  - **Goal:** Create `scripts/ui_mcp_server.py` exposing a standard Model Context Protocol (MCP) tool (`validate_ui`) over stdio. Allows external AI orchestrators (Claude Code, Cursor, OpenCode, Windsurf, Antigravity) to inspect web pages and receive condensed CHISLE visual telemetry.
  - **Files:** `scripts/ui_mcp_server.py`.
  - **Criteria:** MCP server initializes and responds to `tools/list` and `tools/call` over stdio; .amase/test-gate.sh passes.

- [x] **TASK-54: Automatic Sleep & Lid-Close Inhibition via systemd-inhibit in amase**
  - **Goal:** In `amase`, automatically wrap continuous autonomous execution with `systemd-inhibit --what=idle:sleep:handle-lid-switch --who=AMASE --why="AMASE autonomous execution"` when available on Linux systems. Prevents laptop sleep, screen hibernation, or lid-close suspension from terminating running workers or dropping API sockets during long unattended runs.
  - **Files:** `amase`, `README.md`.
  - **Criteria:** `amase` auto-inhibits sleep when started in autonomous mode; releases cleanly on exit; .amase/test-gate.sh passes.

- [x] **TASK-55: UI Validation Fast-Gate Integration in test-gate.sh**
  - **Goal:** In `.amase/test-gate.sh` and `scripts/init-project.sh`, auto-detect frontend projects with active dev servers or static HTML files and integrate optional `amase ui-check` deterministic layout evaluation into the project test gate.
  - **Files:** `.amase/test-gate.sh`, `scripts/init-project.sh`.
  - **Criteria:** `test-gate.sh` can optionally invoke `amase ui-check` for web targets; .amase/test-gate.sh passes.

- [x] **TASK-56: OpenCode SQLite Connection Retry & WAL Pragma Auto-Tuner**
  - **Goal:** In `scripts/dispatch-worker.sh` and `scripts/doctor.py`, add automated SQLite retry loops with exponential backoff on `SQLITE_BUSY` errors, ensuring high-concurrency worker execution never drops database commits.
  - **Files:** `scripts/dispatch-worker.sh`, `scripts/doctor.py`.
  - **Criteria:** `dispatch-worker.sh` includes retry logic for busy SQLite state; `amase doctor` verifies busy_timeout setting; .amase/test-gate.sh passes.

- [x] **TASK-57: Project Governance Auto-Heal & Versioning (Schema v2)**
  - **Goal:** Implement non-destructive auto-heal and schema v2 versioning in `scripts/init-project.sh`, `scripts/doctor.py`, and `amase` to automatically repair missing governance files and migrate configurations on the fly across external repositories.
  - **Files:** `scripts/init-project.sh`, `scripts/doctor.py`, `amase`, `.amase/config.json`, `BACKLOG.md`.
  - **Criteria:** `amase doctor --heal` passes; `scripts/init-project.sh --heal` non-destructively populates missing files without overwriting existing; test gate passes.

- [x] **TASK-58: Retrospective Flight Recorder Precision & Local Ollama OpenCode Fleet Registration**
  - **Goal:** Enhance `scripts/diagnose-failure.py` to classify TypeScript / framework test gate errors (`svelte-check`, `tsc`, `ELIFECYCLE`) as `COMPILER_ERROR` directly from worktrees, add auto-commit test verification in `scripts/dispatch-worker.sh`, and register local Ollama (`qwen2.5-coder:14b`) in `~/.config/opencode/opencode.json`.
  - **Files:** `scripts/diagnose-failure.py`, `scripts/dispatch-worker.sh`, `amase`, `BACKLOG.md`.
  - **Criteria:** `diagnose-failure.py` accurately identifies compile/gate errors; `opencode models` lists `ollama/qwen2.5-coder:14b`; test-gate passes.

- [x] **TASK-59: Decouple Language Dependencies & Universal Manifest Detection**
  - **Goal:** Remove hardcoded Node/WXT assumptions from `generate-agent.sh`, `run-task.sh`, and `test-wiring.sh`. Dynamically resolve project manifest (`Cargo.toml`, `pyproject.toml`, `go.mod`, `package.json`) to protect against unauthorized dependency modifications in pre-commit hooks and worker prompts.
  - **Files:** `scripts/generate-agent.sh`, `scripts/run-task.sh`, `scripts/test-wiring.sh`, `BACKLOG.md`.
  - **Criteria:** Script syntax passes; prompt generation is language-agnostic; test-gate passes.

- [x] **TASK-60: Root CLI Help Menu & Version Flags (--help, --version)**
  - **Goal:** Add structured help menu (`amase --help`, `amase -h`) and version flag (`amase --version`, `amase -v`) displaying command usage, subcommands, sleep inhibition flags, examples, and documentation links without triggering bash fallback errors.
  - **Files:** `amase`, `BACKLOG.md`.
  - **Criteria:** `amase --help` and `amase -v` exit 0 with formatted usage; test gate passes.

- [x] **TASK-61: Dedicated Instant Pre-Flight Inspection CLI (amase status)**
  - **Goal:** Add `amase status [dir]` displaying project type, governance schema version, backlog progress (completed/pending/next task), working tree cleanliness, active worktrees, and model fleet readiness in a single clean 1-read screen.
  - **Files:** `scripts/status.py`, `amase`, `BACKLOG.md`.
  - **Criteria:** `amase status` and `amase status <dir>` exit 0 with unified telemetry; test gate passes.

- [x] **TASK-62: Auto-Commit Dirty Governance State on Main Before Worktree Branching**
  - **Goal:** In `amase`, `scripts/run-task.sh`, and `scripts/parallel_dispatcher.py`, automatically stage and commit uncommitted governance files (`BACKLOG.md`, `.amase/*`) on `main` before branching worktrees. Prevents worktrees from missing newly added backlog tasks and eliminates merge conflicts during task settlement.
  - **Files:** `amase`, `scripts/run-task.sh`, `scripts/parallel_dispatcher.py`, `BACKLOG.md`.
  - **Criteria:** Uncommitted changes to `BACKLOG.md` on main are auto-synced prior to worktree creation; test gate passes.

- [x] **TASK-63: Autonomous Coordinator Guardrails in Global Protocol (GEMINI.md)**
  - **Goal:** Update global protocol in `~/.gemini/config/GEMINI.md` to instruct AI coordinators to use `amase status` and `amase` directly instead of manually inspecting internal orchestrator implementation scripts (`run-task.sh`, `settle-task.sh`, `amase` source) or manually managing git branches.
  - **Files:** `/home/joao/.gemini/config/GEMINI.md`, `README.md`, `BACKLOG.md`.
  - **Criteria:** Protocol explicitly guides clean agents to run `amase status` / `amase` without token-wasting manual script reads.

- [x] **TASK-64: Centralize Retrospective Flight Recorder (~/.amase/retrospectives.jsonl)**
  - **Goal:** Unify scattered local `.amase/retrospectives.jsonl` files into a single persistent global registry at `~/.amase/retrospectives.jsonl` with project tags. Eliminates untracked file pollution across repositories, enables cross-project learned guardrails in `generate-agent.sh`, and integrates with `amase status` and `amase incidents`.
  - **Files:** `scripts/diagnose-failure.py`, `scripts/generate-agent.sh`, `scripts/status.py`, `scripts/engine_incident.py`, `BACKLOG.md`.
  - **Criteria:** Retrospectives write to `~/.amase/retrospectives.jsonl`; `amase incidents` lists global retrospectives; test gate passes.

- [x] **TASK-65: Purge Machine-Specific GEMINI.md & Standardize on Project AGENTS.md**
  - **Goal:** Remove machine-specific `/home/joao/.gemini/config/GEMINI.md` and standardize all coordinator instructions into repository-level `AGENTS.md` and `.amase/` governance generated by `scripts/init-project.sh`. Ensures AMASE projects are fully autonomous and vendor-neutral across all AI tools (Claude Code, Cursor, OpenCode, Windsurf, Antigravity).
  - **Files:** `scripts/init-project.sh`, `BACKLOG.md`.
  - **Criteria:** `~/.gemini/config/GEMINI.md` removed; `init-project.sh` scaffolds `AGENTS.md` with coordinator protocol; test gate passes.

- [x] **TASK-66: Resilient Worker Heartbeat & Extended Watchdog Stall Threshold (90s)**
  - **Goal:** In `scripts/dispatch-worker.sh`, increase stall threshold from 45s to 90s, use `stdbuf -oL -eL` for unbuffered log streaming, and monitor both local worker log and global OpenCode logs so free-fleet models with high queue/thinking latency are not prematurely killed by the watchdog.
  - **Files:** `scripts/dispatch-worker.sh`, `BACKLOG.md`.
  - **Criteria:** Watchdog stall threshold extended to 90s; multi-source log delta tracking; test gate passes.

- [x] **TASK-67: Resolve WATCHDOG_STALE_LOG_QUOTA_LOOP and Scout NoneType Fix**
  - **Goal:** In `scripts/dispatch-worker.sh`, track global `opencode.log` byte offset before model execution and eliminate un-offset tail greps that caused rapid-fire 5s kills and an infinite loop resetting `STALL_SECONDS=0`. Guard `scout.py` line 209 against `NoneType` roadmap path.
  - **Files:** `scripts/dispatch-worker.sh`, `scripts/scout.py`, `BACKLOG.md`.
  - **Criteria:** Global log checks use byte offset slices; outer rapid-fire watchdog quota kill removed; scout handles None roadmap cleanly.

- [x] **TASK-68: Worktree Framework Cache Replication, Quota Cache Manager, Local LLM Gating & Cross-Module Type Exhaustiveness**
  - **Goal:** Resolve worktree build resolution errors, model fallback stall loops, and un-gated slow local model execution.
    1. Replicate framework typegen caches (`.wxt`, `.svelte-kit`, `.nuxt`, `.next/types`, `.astro`) from parent repo into ephemeral worktrees in `scripts/run-task.sh`.
    2. Gate local Ollama models behind explicit opt-in (`allow_local_llm: true` or `AMASE_ALLOW_LOCAL_LLM=1`) in `scripts/dispatch-worker.sh` to prevent 120s stalls on slow local models.
    3. Implement `scripts/quota_manager.py` with 15-minute TTL cooldown caching in `~/.amase/cache/quota.json` to skip exhausted model providers instantly across workers.
    4. Mandate cross-module type exhaustiveness verification across the full repo in `personas/builder.md` and `scripts/generate-agent.sh`.
  - **Files:** `scripts/run-task.sh`, `scripts/dispatch-worker.sh`, `scripts/quota_manager.py`, `personas/builder.md`, `scripts/generate-agent.sh`, `.amase/test-gate.sh`, `BACKLOG.md`.
  - **Criteria:** Test gate passes with exit code 0; worktree cache replicates cleanly; quota cooldown skips dead models instantly.

- [x] **TASK-69: Universal Linux Terminal Discovery & Fallback Window Spawning**
  - **Goal:** In `scripts/dispatch-worker.sh`, replace hardcoded `PTYXIS_BIN` with auto-discovery across `ptyxis`, `gnome-terminal`, `kitty`, `alacritty`, `wezterm`, `konsole`, and `xterm` (configurable via `AMASE_TERMINAL`). Implement `--new-window` fallback when `--tab` cannot find an active window, guaranteeing a visible terminal window opens reliably.
  - **Files:** `scripts/dispatch-worker.sh`, `BACKLOG.md`.
  - **Criteria:** Universal terminal detection; tab-to-window fallback; test gate passes cleanly.

- [x] **TASK-70: Fleet Fallback Reordering, Quota Cache Awareness & Ollama Opt-In in fleet.py**
  - **Goal:** In `scripts/fleet.py` (`query_fleet`), re-order providers to prioritize fast cloud endpoints (Direct Groq and GitHub Models at 1-2s response) ahead of OpenCode CLI, integrate `quota_manager` to skip exhausted free pools, and gate local Ollama behind explicit opt-in (`AMASE_ALLOW_LOCAL_LLM=1`) to eliminate 146%+ CPU lockups on Sentinel/Scout.
  - **Files:** `scripts/fleet.py`, `BACKLOG.md`.
  - **Criteria:** Python compiled cleanly; test gate passes; scout and sentinel execute via fast cloud APIs.

- [x] **TASK-71: Sentinel Flag Argument Parser & Universal Terminal in Settlement**
  - **Goal:** In `scripts/sentinel.py`, use `argparse` for `--repo` and `--base` to eliminate argument collision where passing `--repo` created a literal directory named `--repo`. In `scripts/settle-task.sh`, replace hardcoded Ptyxis with universal terminal auto-discovery (`ptyxis`, `gnome-terminal`, `kitty`, `alacritty`, `wezterm`, `konsole`, `xterm`) and window fallback.
  - **Files:** `scripts/sentinel.py`, `scripts/settle-task.sh`, `BACKLOG.md`.
  - **Criteria:** Sentinel cleanly accepts `--repo <path>` and positional path; settle-task uses universal terminal; test gate passes.

- [x] **TASK-72: Semantic Backlog De-duplication, Empty Settlement Rejection, Transient Retry Backoff & Auto-Cleanup Traps**
  - **Goal:** Address orchestrator friction points:
    1. In `scripts/scout.py`, supply completed task titles to scout prompt and implement token-based Jaccard similarity in `--sanitize` to prevent duplicate slice proposals (e.g. Lever ATS Adapter, QuickFill).
    2. In `scripts/settle-task.sh`, reject settlements where git diff modifies only governance/metadata files (`.amase-*`, `.md`) without modifying functional source/test code.
    3. In `amase`, add 2x retry loop with exponential backoff (30s, 60s) on worker failure before halting to absorb transient 429/503 rate limits.
    4. In `scripts/dispatch-worker.sh` and `amase`, implement `SIGINT`/`SIGTERM` interrupt traps and timeout handlers that cleanly run `abort-task.sh` to prevent orphaned worktrees.
  - **Files:** `scripts/scout.py`, `scripts/settle-task.sh`, `scripts/dispatch-worker.sh`, `amase`, `BACKLOG.md`.
  - **Criteria:** Test gate passes with exit code 0; duplicate tasks rejected; empty settlements blocked; worktrees clean on interrupt.

- [x] **TASK-73: Adaptive Zero-Commit Guardrail (MODEL_ABORT Resolution)**
  - **Goal:** Close the loop on retrospective flight recorder findings: when `MODEL_ABORT` is detected in `~/.amase/retrospectives.jsonl`, dynamically inject adaptive instructions via `scripts/generate-agent.sh` and `personas/builder.md` mandating that workers never exit with zero commits; if a feature already exists, they must add/expand a unit test and commit `test(TASK-XX): verify criteria`.
  - **Files:** `scripts/generate-agent.sh`, `personas/builder.md`, `BACKLOG.md`.
  - **Criteria:** Test gate passes with exit code 0; generate-agent dry-run passes.

- [x] **TASK-74: Failover Error Handoff, Success Win-Rate Tracking & Engine Version in Status**
  - **Goal:**
    1. In `scripts/dispatch-worker.sh`, implement priority error handoff: when model $N$ fails, capture test-gate/compiler errors and inject into model $N+1$'s prompt so subsequent models fix the failure instead of starting blind.
    2. In `scripts/settle-task.sh` and `scripts/diagnose-failure.py`, record `SUCCESS` settlements to flight recorder for positive feedback.
    3. In `scripts/status.py`, report `AMASE Engine: v2.1.0 (<commit>) at <path>` and win-rate statistics (`X settled, Y incidents (Z% win rate)`).
  - **Files:** `scripts/dispatch-worker.sh`, `scripts/settle-task.sh`, `scripts/diagnose-failure.py`, `scripts/status.py`, `BACKLOG.md`.
  - **Criteria:** Test gate passes with exit code 0; amase status displays engine version and win rates; error handoff injected dynamically into next candidate model.

- [x] **TASK-75: Dedicated Python Unit Test Suite (`tests/`) & Test Gate CI Integration**
  - **Goal:** Implement a comprehensive unit test suite in `tests/` covering core AMASE Python modules using standard library `unittest` (zero `pip` dependencies):
    1. `tests/test_quota_manager.py`: Provider normalization, TTL expiration, and cache clearing.
    2. `tests/test_scout.py`: Markdown block parsing, task ID extraction, domain token filtering, and duplicate title detection.
    3. `tests/test_diagnose.py`: Failure log regex classification (`COMPILER_ERROR`, `QUOTA_EXHAUSTED`, `SOCKET_STALL`, `MODEL_ABORT`).
    4. `tests/test_status.py`: Project type detection (Node, Rust, Python, Go, Generic), backlog math, and retrospective win-rate statistics.
    5. Wire `python3 -m unittest discover tests` into `.amase/test-gate.sh`.
  - **Files:** `tests/__init__.py`, `tests/test_quota_manager.py`, `tests/test_scout.py`, `tests/test_diagnose.py`, `tests/test_status.py`, `scripts/scout.py`, `scripts/diagnose-failure.py`, `.amase/test-gate.sh`, `BACKLOG.md`.
  - **Criteria:** 16 unit tests pass in ~1.1s; test gate passes cleanly with exit code 0.

- [x] **TASK-76: Suppress OpenCode Info Logs in Visible Worker Tab**
  - **Goal:** Run OpenCode with `--log-level WARN --print-logs` so stdout only displays essential agent actions, diffs, and warnings rather than noisy framework internals.
  - **Files:** `scripts/dispatch-worker.sh`, `BACKLOG.md`.
  - **Criteria:** Visible worker terminal displays only meaningful agent progress.

- [x] **TASK-77: Graceful Abort & Tab Cleanup on Fleet Exhaustion**
  - **Goal:** Handle full fleet exhaustion cleanly without SIGKILL/Signal 9 crashes; ensure failed worker terminal tabs close cleanly and prevent zombie tabs on retry.
  - **Files:** `scripts/abort-task.sh`, `scripts/dispatch-worker.sh`, `BACKLOG.md`.
  - **Criteria:** `abort-task.sh` cleanly terminates worker processes with `pkill -TERM`, removes worktrees and branches without errors.

- [x] **TASK-78: Automated Token Context Injection & Settlement UI Validator**
  - **Goal:** Wire design token injection into `scripts/generate-agent.sh` and add automated UI validation gate in `scripts/settle-task.sh`.
  - **Files:** `scripts/generate-agent.sh`, `scripts/settle-task.sh`, `BACKLOG.md`.
  - **Criteria:** Injected design tokens allow workers to adhere to project UI system; settlement gate verifies UI conformance.

- [x] **TASK-79: WCAG Color Contrast & Form Misalignment Detection in Heuristics**
  - **Goal:** Add WCAG 2.1 AA relative luminance contrast checks (<4.5:1) and form column alignment jitter detection (3-24px) to `scripts/ui_heuristics.js` and `scripts/ui_formatter.py`.
  - **Files:** `scripts/ui_heuristics.js`, `scripts/ui_formatter.py`, `BACKLOG.md`.
  - **Criteria:** Unit tests and self-test pass with contrast and form alignment scoring.

- [x] **TASK-80: Deep Compiler & Typecheck Diagnostic Handoff**
  - **Goal:** Capture granular typecheck/compiler errors (file names, line numbers, error descriptions from `svelte-check` / `tsc` / `cargo check`) in `scripts/dispatch-worker.sh` for model failover handoff.
  - **Files:** `scripts/dispatch-worker.sh`, `BACKLOG.md`.
  - **Criteria:** Model failover prompt includes the exact error lines from previous attempt.

- [x] **TASK-81: Retrospective Settlement Rejections, Auto-Commit Hygiene & PTY Hangup**
  - **Goal:** Record settlement rejections (`EMPTY_DIFF`, `SETTLEMENT_REJECTED`) in flight recorder; filter out `.amase*` and `telemetry.jsonl` from auto-commits; hangup worker PTY master (`pkill -HUP -t $WORKER_TTY`) on abort; add Invariant 9 enforcing functional source/test edits.
  - **Files:** `scripts/diagnose-failure.py`, `scripts/dispatch-worker.sh`, `scripts/settle-task.sh`, `scripts/abort-task.sh`, `personas/builder.md`, `scripts/generate-agent.sh`, `BACKLOG.md`.
  - **Criteria:** `EMPTY_DIFF` recorded in retrospectives; dead Ptyxis tabs closed via PTY hangup; non-source changes rejected.

- [x] **TASK-82: Milestone Progress Banners & Active Model Heartbeats**
  - **Goal:** Print visible milestone banners in `amase` coordinator terminal (`[▶] STARTING TASK`, `[✓] TASK COMPLETED & SETTLED`), track active model in status, and output 15s heartbeats.
  - **Files:** `amase`, `scripts/dispatch-worker.sh`, `scripts/settle-task.sh`, `BACKLOG.md`.
  - **Criteria:** User sees immediate visual feedback in coordinator terminal on task start, attempt, and settlement.

- [x] **TASK-83: Worker Tab Diff Summary & Clean Tab Auto-Close**
  - **Goal:** Inside visible worker tabs, show git commit message and list of changed files with a 3s countdown before tab auto-closes.
  - **Files:** `scripts/dispatch-worker.sh`, `BACKLOG.md`.
  - **Criteria:** Worker tab shows clean summary of changes and exits cleanly.

- [x] **TASK-84: Ground Proposed Task Files in Scout Using Repository File Tree**
  - **Goal:** In `scripts/scout.py`, query `git ls-files src/ lib/ entrypoints/` and pass the top existing source files to the Scout prompt to eliminate hallucinated file paths in proposed backlog tasks.
  - **Files:** `scripts/scout.py`, `BACKLOG.md`.
  - **Criteria:** Scout receives real file paths in prompt context; passes test-gate.

- [x] **TASK-85: Fix Scout NoneType Error when Roadmap File is Not Specified or Missing**
  - **Goal:** In `scripts/scout.py`, safely handle `project_roadmap_path` / `roadmap_file` when it is `None` or absent in `discover_tasks()` to prevent `TypeError: stat: path should be string, bytes, os.PathLike or integer, not NoneType`.
  - **Files:** `scripts/scout.py`, `BACKLOG.md`.
  - **Criteria:** `scout.py` safely handles null roadmap without throwing TypeError; passes `.amase/test-gate.sh`.

- [x] **TASK-86: Support `amase run` Alias, `--headless` Flags & Non-Interactive TTY Auto-Detection**
  - **Goal:**
    1. In `amase`, handle `run` subcommand alias and `--headless` / `--no-gui` flags so automated agent sessions do not treat `run` as a target directory path.
    2. In `scripts/dispatch-worker.sh`, auto-detect non-interactive terminals (`[ ! -t 1 ]`) or headless flags and default `USE_GUI_TAB=0` to prevent Ptyxis tab stalls in agent subshells.
    3. Fix `0\n0` arithmetic error in task counter and `jq` boolean parsing for `builder_visible_tab`.
  - **Files:** `amase`, `scripts/dispatch-worker.sh`, `BACKLOG.md`.
  - **Criteria:** `amase run -h` and `amase run --headless -v` exit 0; test gate passes cleanly.

- [x] **TASK-87: Harden Post-Settle Counters, Single-Task (--once) Execution & AGENTS.md Protocol**
  - **Goal:**
    1. In `amase`, eliminate latent `grep -c || echo "$DONE_TASKS"` bug on line 480 and harden all task/pending counters against non-zero exit codes.
    2. Add `--once` / `-1` / `step` CLI flag to `amase` for single-step deterministic execution in agent tool calls.
    3. In `scripts/init-project.sh` and `AGENTS.md`, explicitly declare `amase` as an external CLI binary to prevent LLM tool emulation and enforce `run_command` invocation.
  - **Files:** `amase`, `scripts/init-project.sh`, `AGENTS.md`, `BACKLOG.md`.
  - **Criteria:** `amase --once -h` exits 0; `init-project.sh` dry-run produces updated protocol; test gate passes cleanly.

- [x] **TASK-ENG-01: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-85': All worker fleet models failed without producing a valid git commit for TASK-85
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** python3 -m py_compile scripts/dispatch-worker.sh 2>/dev/null || bash -n scripts/dispatch-worker.sh; .amase/test-gate.sh passes.

- [x] **TASK-UI-01: Show commit summary & 3‑second countdown in visible worker tabs**
  - **Goal:** After a worker finishes its task, display the git commit message and list of changed files, then auto‑close the tab after a 3‑second countdown.
  - **Files:** `scripts/dispatch-worker.sh`, `BACKLOG.md`
  - **Criteria:**  

- [x] **TASK-88: Rewrite `personas/coordinator.md` as Universal AMASE Supervisor Maestro**
  - **Goal:** Replace obsolete Orca references in `personas/coordinator.md` with the modern AMASE Supervisor Maestro persona defining clear routing between User, Project Manager (`pm`), Builder (`amase`), Scout, and Sentinel, strict state-machine transitions (`amase status`, `BACKLOG.md`), context shaping, and zero direct code edits (keep under 3KB).
  - **Files:** `personas/coordinator.md`.
  - **Criteria:** `! grep -qi "orca" personas/coordinator.md` exits 0; file size <= 3072 bytes; `.amase/test-gate.sh` passes with exit code 0.

- [x] **TASK-89: Decouple Core Personas (`builder.md`, `sentinel.md`, `designer.md`, `reviewer.md`) from Specific Projects**
  - **Goal:** Remove hardcoded references to Kandidat, Svelte, WXT, Manifest V3, Chrome Web Store, and ATS platforms from `personas/builder.md`, `personas/sentinel.md`, `personas/designer.md`, and `personas/reviewer.md`, replacing them with universal software engineering invariants (Ponytail/YAGNI, standard library first, `.amase/test-gate.sh`, design token compliance when present, strict language type safety, <3KB each).
  - **Files:** `personas/builder.md`, `personas/sentinel.md`, `personas/designer.md`, `personas/reviewer.md`.
  - **Criteria:** `! grep -rniE "kandidat|svelte|wxt|manifest v3|orca|greenhouse|workday|ashby|chrome web store|simplify|teal|applyall" personas/builder.md personas/sentinel.md personas/designer.md personas/reviewer.md` exits 0; `.amase/test-gate.sh` passes with exit code 0.

- [x] **TASK-90: Decouple Scout Persona & `scripts/scout.py` from Project-Specific Domain**
  - **Goal:** Rewrite `personas/scout.md` as a generic Autonomous Discovery & Gap Analysis persona (using `.amase/scope.md`, `.amase/discovery.md`, recent commits, and test gaps instead of browser extension/ATS intelligence), and update `scripts/scout.py` `git ls-files` discovery to inspect real repo source files generically without hardcoding `entrypoints/` (keep `tests/test_scout.py` passing).
  - **Files:** `personas/scout.md`, `scripts/scout.py`, `tests/test_scout.py`.
  - **Criteria:** `! grep -rniE "manifest v3|browser extension|entrypoints|greenhouse|workday|ashby|kandidat" personas/scout.md scripts/scout.py` exits 0; `python3 -m unittest discover tests` and `.amase/test-gate.sh` pass with exit code 0.

- [x] **TASK-91: Implement Project Manager (`pm`) Persona & `scripts/pm.py` Requirement Decomposer**
  - **Goal:** Create `personas/pm.md` (Project Manager persona dedicated to translating user requests and current project status into 1-3 minimal, atomic, verifiable vertical-slice tasks) and `scripts/pm.py` (CLI accepting `--objective`, `--backlog`, `--scope`, `--status`, `--dry-run`, reusing `scripts/fleet.py` and `scripts/scout.py` deduplication/formatting and real `git ls-files`), plus unit tests in `tests/test_pm.py`.
  - **Files:** `personas/pm.md`, `scripts/pm.py`, `tests/test_pm.py`.
  - **Criteria:** `python3 scripts/pm.py --help` exits 0; `python3 -m unittest tests/test_pm.py` passes; `.amase/test-gate.sh` passes with exit code 0.

- [x] **TASK-92: Wire Project Manager (`amase task`) & Config Routing into CLI and `generate-agent.sh`**
  - **Goal:** Update `amase` so `amase task "<goal>"` invokes `scripts/pm.py` (passing current status/scope/backlog) instead of `scout.py`, register `pm` routing in `.amase/config.json` and `scripts/init-project.sh`, and ensure `scripts/generate-agent.sh` stays compatible with decoupled personas.
  - **Files:** `amase`, `scripts/init-project.sh`, `scripts/generate-agent.sh`, `.amase/config.json`.
  - **Criteria:** `amase --help` documents `task` powered by Project Manager; `.amase/test-gate.sh` passes with exit code 0.

- [x] **TASK-93: Clean Worker Terminal Stream Filter & Gemini 3.8 Flash Tier**
  - **Goal:** Create `scripts/stream_filter.py` (Python stdlib) to write raw `agy` NDJSON events to a log file while printing only concise human-readable actions to the terminal (`[tool] <name> -> <target>`, `[agent] <summary>`, `[done] <status> (<duration>s)`), update `[Heartbeat]` in `scripts/dispatch-worker.sh` to avoid raw JSON fragments, and switch default Pro tier primary to `agy/gemini-3.8-flash-medium` (fallback `agy/gemini-3.8-flash-high`, `agy/gemini-4-hydrogen-medium`) in `scripts/dispatch-worker.sh` and `gemini-3.8-flash-low` in `scripts/fleet.py`, with unit tests in `tests/test_stream_filter.py`.
  - **Files:** `scripts/stream_filter.py`, `scripts/dispatch-worker.sh`, `scripts/fleet.py`, `tests/test_stream_filter.py`.
  - **Criteria:** `python3 -m unittest tests/test_stream_filter.py` passes; `grep -q "gemini-3.8-flash-medium" scripts/dispatch-worker.sh` exits 0; `.amase/test-gate.sh` passes with exit code 0.

- [x] **TASK-94: Structured Task Milestone Banner Script (`scripts/task_banner.py`)**
  - **Goal:** Create `scripts/task_banner.py` (Python stdlib) to render compact, structured status cards at task start and task completion/failure (Task ID, Title, Model, Worktree/Branch, Files Modified, Duration, and Progress `done/total (pct%) | pending`), wire it into `amase` at task dispatch and settlement, and add unit tests in `tests/test_task_banner.py`.
  - **Files:** `scripts/task_banner.py`, `amase`, `tests/test_task_banner.py`.
  - **Criteria:** `python3 scripts/task_banner.py --help` exits 0; `python3 -m unittest tests/test_task_banner.py` passes; `.amase/test-gate.sh` passes with exit code 0.

- [x] **TASK-100: Fix Dispatch Quota False Positives, Raise Timeout to 800s & Prevent Stream Filter Stall Alerts**
  - **Goal:** Disambiguate quota detection in `scripts/dispatch-worker.sh` to prevent false positive aborts when reading code files containing quota terms, raise execution timeout to 800s, and tune `scripts/stream_filter.py` activity heartbeats to suppress false 90-second stall warnings during sustained generation.
  - **Files:** `scripts/dispatch-worker.sh`, `scripts/stream_filter.py`, `tests/test_stream_filter.py`
  - **Criteria:** `python3 -m unittest tests/test_stream_filter.py` passes && `bash -n scripts/dispatch-worker.sh` exits 0 && `grep -q "800" scripts/dispatch-worker.sh` exits 0

- [x] **TASK-101: Read-Only Researcher Workflow (`researcher.md`, `research.py`, `amase research`)**
  - **Goal:** Implement the `researcher` persona and execution script to run read-only codebase and dependency investigations producing a dense `<2KB` brief before task decomposition, and wire `amase research` into the CLI.
  - **Files:** `personas/researcher.md`, `scripts/research.py`, `amase`, `tests/test_research.py`
  - **Criteria:** `python3 -m unittest tests/test_research.py` passes && `python3 scripts/research.py --help` exits 0 && `bash -n amase` exits 0

- [x] **TASK-102: Backlog Archival and Prompt Token Audit Tooling**
  - **Goal:** Add `scripts/archive_backlog.py` to archive completed tasks to `BACKLOG_ARCHIVE.md` while keeping active tasks in `BACKLOG.md`, and `scripts/token_audit.py` to audit prompt token bloat across `personas/` and `prompts/`.
  - **Files:** `scripts/archive_backlog.py`, `scripts/token_audit.py`, `tests/test_token_hygiene.py`
  - **Criteria:** `python3 -m unittest tests/test_token_hygiene.py` passes && `python3 scripts/archive_backlog.py --help` exits 0 && `python3 scripts/token_audit.py --help` exits 0

- [x] **TASK-103: Strip Deprecated MV3 and DOM Strings from Sentinel Persona and Tests**
  - **Goal:** Cleanse domain-specific Chrome MV3 and browser DOM residual strings from `scripts/sentinel.py` and its test suite to decouple Sentinel as a generic static analysis heuristic engine.
  - **Files:** `scripts/sentinel.py`, `tests/test_sentinel.py`
  - **Criteria:** `python3 -m unittest tests/test_sentinel.py` passes && `! grep -Ei "chrome\.|manifest\.json|document\.getElementById" scripts/sentinel.py` exits 0

- [x] **TASK-104: Context Pruner and Comment Stripper for Injected Worker Prompts**
  - **Goal:** Add lightweight comment and empty-line pruning logic to `scripts/generate-agent.sh` when compiling prompt rules to reduce child worker token consumption by 30-40%.
  - **Files:** `scripts/generate-agent.sh`, `tests/test_generate_agent.py`
  - **Criteria:** `bash -n scripts/generate-agent.sh` exits 0 && `python3 -m unittest tests/test_generate_agent.py` passes

- [x] **TASK-106: Test Suite and Static Health Verification for Doctor Script**
  - **Goal:** Add unit tests covering environment checks, dependency validation, and git state diagnosis in `scripts/doctor.py` to eliminate test coverage gaps.
  - **Files:** `scripts/doctor.py`, `tests/test_doctor.py`
  - **Criteria:** `python3 -m unittest tests/test_doctor.py` passes && `python3 scripts/doctor.py --help` exits 0

- [x] **TASK-107: Route Research Subcommand in CLI and Add CLI Subcommand Verification Tests**
  - **Goal:** Wire the `research` subcommand in `amase` to invoke `scripts/research.py` with forwarded arguments and verify the dispatch via unit tests.
  - **Files:** `amase`, `tests/test_amase_cli.py`
  - **Criteria:** `bash -n amase` exits 0 && `python3 -m unittest tests/test_amase_cli.py` exits 0

- [x] **TASK-108: Single Source VERSION File Read by amase and status.py**
  - **Goal:** Create a root `VERSION` file storing version 2.2.0 and update `amase` and `scripts/status.py` to read it dynamically with graceful fallback.
  - **Files:** `VERSION`, `amase`, `scripts/status.py`
  - **Criteria:** `bash -n amase` exits 0 && `python3 -c "import scripts.status"` exits 0 && grep -q "2.2.0" VERSION

- [x] **TASK-109: Integrate task_banner.py Lifecycle Hooks into amase Execution Loop**
  - **Goal:** Invoke `scripts/task_banner.py` hooks inside `amase` at task start, test validation, and settlement stages to render structured ANSI terminal banners.
  - **Files:** `amase`, `scripts/task_banner.py`
  - **Criteria:** `bash -n amase` exits 0 && python3 -m unittest discover -s tests -p "test_*.py"

- [x] **TASK-110: Update AGENTS.md Template in init-project.sh with Orchestrator Invariants**
  - **Goal:** Refresh the embedded `AGENTS.md` template in `scripts/init-project.sh` to enforce one-command autonomous execution, CLI invocation, and core protocol invariants.
  - **Files:** `scripts/init-project.sh`
  - **Criteria:** `bash -n scripts/init-project.sh` exits 0 && bash -c ".amase/test-gate.sh" exits 0

- [x] **TASK-112: Integrate Backlog Archival Step into Task Settlement**
  - **Goal:** Trigger `scripts/archive_backlog.py` inside `scripts/settle-task.sh` upon task completion to keep active backlog size minimal.
  - **Files:** `scripts/settle-task.sh`
  - **Criteria:** bash -n scripts/settle-task.sh && grep -q "archive_backlog.py" scripts/settle-task.sh && .amase/test-gate.sh

- [x] **TASK-113: Condense Design Prompt Under 3KB Token Diet**
  - **Goal:** Compress `prompts/design.md` below 3072 bytes (768 tokens) while preserving core visual tokens, style rules, and layout constraints so strict token audit passes.
  - **Files:** `prompts/design.md`
  - **Criteria:** python3 scripts/token_audit.py --strict && test $(wc -c < prompts/design.md) -le 3072

- [x] **TASK-114: Ignore and Untrack Runtime Artifacts Across Git and Scripts**
  - **Goal:** Exclude `.amase-*` and `.amase_*` patterns in `.gitignore` and initialization scripts, untrack existing tracked `.amase-*` files, and ensure worker auto-commit skips staging them.
  - **Files:** `.gitignore`, `scripts/init-project.sh`, `scripts/run-task.sh`, `scripts/dispatch-worker.sh`
  - **Criteria:** bash -n scripts/init-project.sh && bash -n scripts/run-task.sh && bash -n scripts/dispatch-worker.sh && grep -qE "^\.amase[-_]\*" .gitignore && .amase/test-gate.sh

- [x] **TASK-115: Remove Legacy Unreferenced Scripts and Update References**
  - **Goal:** Delete obsolete scripts `scripts/opencode-fleet`, `scripts/scout-tools.py`, and `scripts/switch-model`, verifying no active references remain across tracked code and docs.
  - **Files:** `scripts/opencode-fleet`, `scripts/scout-tools.py`, `scripts/switch-model`
  - **Criteria:** test ! -e scripts/opencode-fleet && test ! -e scripts/scout-tools.py && test ! -e scripts/switch-model && ! git grep -Eq "opencode-fleet|scout-tools\.py|switch-model" -- ':!BACKLOG.md' && .amase/test-gate.sh

- [x] **TASK-116: Document New CLI Commands, Flags, Personas, and Schema in README.md + CLI Sync Test**
  - **Goal:** Update `README.md` to document `amase run`, `amase research`, CLI flags (`--headless`, `--pro`, `--once`, `--set-tier`), Project Manager and Researcher personas, updated config schema, and new scripts (fixing `/home/joao/dev/orchestrator` -> `/home/joao/dev/amase` and `$0` fleet wording), and add README CLI command/flag sync assertions in `tests/test_cli_wiring.py`.
  - **Files:** `README.md`, `tests/test_cli_wiring.py`
  - **Criteria:** grep -q "amase run" README.md && grep -q "amase research" README.md && grep -q -- "--headless" README.md && grep -q -- "--set-tier" README.md && grep -q "Project Manager" README.md && grep -q "Researcher" README.md && python3 -m unittest tests/test_cli_wiring.py && .amase/test-gate.sh

- [x] **TASK-117: Prioritize gemini-4-hydrogen-medium in Builder Pro Dispatch & Deduplicate Post-Settle Sentinel**
  - **Goal:** Promote `agy/gemini-4-hydrogen-medium` as primary model before `gemini-3.8-flash` in `FLEET_MODELS` Pro tier dispatch, and remove duplicate post-settle sentinel execution from the `amase` orchestrator loop.
  - **Files:** `scripts/dispatch-worker.sh`, `amase`
  - **Criteria:** grep -q 'agy/gemini-4-hydrogen-medium' scripts/dispatch-worker.sh && ! grep -q 'sentinel.py' amase && bash -n scripts/dispatch-worker.sh && bash -n amase && .amase/test-gate.sh

- [x] **TASK-118: Parse agy JSON Token Usage in Fleet and Settlement Scripts**
  - **Goal:** Extract and record input and output token usage directly from agy output in `scripts/fleet.py` and `scripts/settle-task.sh` instead of falling back to stale OpenCode SQLite rows when agy ran.
  - **Files:** `scripts/fleet.py`, `scripts/settle-task.sh`, `tests/test_fleet.py`
  - **Criteria:** python3 -m unittest tests/test_fleet.py && bash -n scripts/settle-task.sh && .amase/test-gate.sh

- [x] **TASK-119: Add free‑API routing entries to LiteLLM config**
  - **Goal:** Insert Kilo, Mistral, OpenCode Zen, and LLM7.io base URLs into `config/litellm-config.yaml` so LiteLLM can route free‑model calls without hard‑coded secrets.
  - **Files:** `config/litellm-config.yaml`
  - **Criteria:** `grep -q 'api.kilo.ai/api/gateway' config/litellm-config.yaml && grep -q 'api.mistral.ai/v1' config/litellm-config.yaml && grep -q 'opencode.ai/zen/v1' config/litellm-config.yaml && grep -q 'api.llm7.io/v1' config/litellm-config.yaml && python -c "import yaml,sys; yaml.safe_load(open('config/litellm-config.yaml'))" && .amase/test-gate.sh`

- [x] **TASK-120: Wire environment‑based URLs into fleet script**
  - **Goal:** Modify `scripts/fleet.py` to read `KILO_API_URL`, `MISTRAL_API_URL`, `OPENCODE_ZEN_API_URL`, and `LLM7_API_URL` from `os.environ` and use them when constructing API requests.

- [x] **TASK-124: Tighten forbidden .env check in scripts/settle-task.sh**
  - **Goal:** Replace the loose substring check for “.env” with the exact regex `(^|/)\.env$` so that only a true `.env` file is rejected and `.env.example` is allowed.
  - **Files:** scripts/settle-task.sh
  - **Criteria:** `grep -qE '(^|/)\.env\$' scripts/settle-task.sh && bash -

- [x] **TASK-121: Add new API key placeholders to .env.example**
  - **Goal:** Insert `OPEN_ROUTER_API_KEY`, `KILO_API_KEY`, `MISTRAL_API_KEY`, `OPENCODE_ZEN_API_KEY`, and `LLM7_API_KEY` entries with empty values into the root `.env.example` file.
  - **Files:** `.env.example`
  - **Criteria:** `grep -q '^OPEN_ROUTER_API_KEY=' .env.example && grep -q '^KILO_API_KEY=' .env.example && grep -q '^MISTRAL_API_KEY=' .env.example && grep -q '^OPENCODE_ZEN_API_KEY=' .env.example && grep -q '^LLM7_API_KEY=' .env.example && .amase/test-gate.sh`

- [x] **TASK-122: Extend scripts/doctor.py to verify new API keys**
  - **Goal:** Update `scripts/doctor.py` to read the five new environment variables and emit a warning if any are unset, keeping the script lightweight and using only the Python standard library.
  - **Files:** `scripts/doctor.py`
  - **Criteria:** `grep -q 'OPEN_ROUTER_API_KEY' scripts/doctor.py && grep -q 'KILO_API_KEY' scripts/doctor.py && grep -q 'MISTRAL_API_KEY' scripts/doctor.py && grep -q 'OPENCODE_ZEN_API_KEY' scripts/doctor.py && grep -q 'LLM7_API_KEY' scripts/doctor.py && python -m py_compile scripts/doctor.py && .amase/test-gate.sh`

- [x] **TASK-123: Implement live model discovery with cache in scripts/fleet.py**
  - **Goal:** Add `scripts/fleet.py` that scans agy and OpenCode model directories, caches the discovered model IDs in a JSON file, and exposes a `get_models()` helper.
  - **Files:** `scripts/fleet.py`
  - **Criteria:** `grep -q 'def get_models' scripts/fleet.py && grep -q 'CACHE_FILE' scripts/fleet.py && python -m py_compile scripts/fleet.py && .amase/test-gate.sh`

- [x] **TASK-125: Build defer manager module and unit tests**
  - **Goal:** Create `scripts/defer.py` to add, list, and promote `DEFER-XX` items in `.amase/discovery.md` and check `is_blocked_path()` against `.amase/scope.md` and `.amase/discovery.md`, covered by unit tests in `tests/test_defer.py`.
  - **Files:** `scripts/defer.py`, `tests/test_defer.py`
  - **Criteria:** `python3 -m unittest tests/test_defer.py` exits 0.

- [x] **TASK-126: Filter deferred and blocked paths in pm and scout**
  - **Goal:** Update `scripts/pm.py` and `scripts/scout.py` to ignore `[DEFERRED]` sections in `.amase/discovery.md` and reject tasks touching `defer.is_blocked_path()`.
  - **Files:** `scripts/pm.py`, `scripts/scout.py`
  - **Criteria:** `python3 -m py_compile scripts/pm.py scripts/scout.py` exits 0.

- [x] **TASK-127: Wire defer CLI command and update README**
  - **Goal:** Route `amase defer` in `amase` (`--help` and subcommand) to `scripts/defer.py` and document `amase defer` concisely in `README.md` while keeping `README.md` at <= 220 lines.
  - **Files:** `amase`, `README.md`
  - **Criteria:** `bash -n amase && test "$(wc -l < README.md)" -le 220` exits 0.

- [x] **TASK-128: Add defer CLI wiring tests**
  - **Goal:** Update `tests/test_cli_wiring.py` to verify `amase defer` subcommand routing and `--help` output.
  - **Files:** `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-132: Print task description header in worker terminal**
  - **Goal:** Update `scripts/dispatch-worker.sh` to extract Title, Goal, and Files from `.amase-task-prompt.txt`, set a short title in the terminal tab, and print a 3-line task header inside the worker terminal, with unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `bash -n scripts/dispatch-worker.sh && python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-133: Surface concrete failure reason in settlement and retries**
  - **Goal:** Update `scripts/settle-task.sh` to extract the exact failing Criteria, test error, forbidden file, or git merge line as the failure Reason instead of generic `SETTLEMENT_REJECTED`, with unit tests in `tests/test_settle_task.py`.
  - **Files:** `scripts/settle-task.sh`, `tests/test_settle_task.py`
  - **Criteria:** `bash -n scripts/settle-task.sh && python3 -m unittest tests/test_settle_task.py` exits 0.

- [x] **TASK-134: Add end-of-run summary and notify-send alert in amase**
  - **Goal:** Update `amase` to print a clean summary of settled vs failed tasks with exact failure reason and trigger `notify-send` if installed when `amase` finishes or halts, with unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `amase`, `tests/test_cli_wiring.py`
  - **Criteria:** `bash -n amase && python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-135: Ignore and untrack .amase/failures artifacts**
  - **Goal:** Add `.amase/failures/` to `.gitignore` and `scripts/init-project.sh`, and untrack committed `.amase/failures/TASK-02.*` files.
  - **Files:** `.gitignore`, `scripts/init-project.sh`
  - **Criteria:** `git check-ignore -q .amase/failures/ && test -z "$(git ls-files .amase/failures/)" && grep -q '\.amase/failures/' scripts/init-project.sh`

- [x] **TASK-136: Isolate failure tests to tempdir**
  - **Goal:** Isolate failure artifact tests to a temporary directory in `tests/test_run_task.py` so test runs do not write to `.amase/failures/`.
  - **Files:** `tests/test_run_task.py`
  - **Criteria:** `python3 -m unittest tests/test_run_task.py`

- [x] **TASK-137: Reject .amase/failures commits in settle-task**
  - **Goal:** Update the diff audit in `scripts/settle-task.sh` to reject any `.amase/failures/` path as a forbidden runtime artifact and add unit test coverage in `tests/test_settle_task.py`.
  - **Files:** `scripts/settle-task.sh`, `tests/test_settle_task.py`
  - **Criteria:** `python3 -m unittest tests/test_settle_task.py`

- [x] **TASK-138: Optimize generate-agent prefix cache and DSL boundaries**
  - **Goal:** Move static scope and persona directives before dynamic Timestamp/Target Project/AST/Task sections in `scripts/generate-agent.sh`, deduplicate repeated BUILDER BOUNDARIES rules into a compact DSL preserving NEVER/ONLY/paths, and scope adaptive guardrails to local repo `retrospectives.jsonl` with unit tests.
  - **Files:** `scripts/generate-agent.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py`

- [x] **TASK-139: Gate ui-ux-pro-max skill and deduplicate worktree skills**
  - **Goal:** Update `scripts/run-task.sh` so `ui-ux-pro-max` is only copied into worktrees on UI tasks and avoid duplicating both `skills/` and `.agents/skills/`, with unit tests in `tests/test_run_task.py`.
  - **Files:** `scripts/run-task.sh`, `tests/test_run_task.py`
  - **Criteria:** `python3 -m unittest tests/test_run_task.py`

- [x] **TASK-140: Sync amase-invariants and trim skill boilerplate**
  - **Goal:** Reconcile `skills/amase-invariants/SKILL.md` and `.agents/skills/amase-invariants/SKILL.md` so both share identical, compact rules with all NEVER/paths invariants intact.
  - **Files:** `skills/amase-invariants/SKILL.md`, `.agents/skills/amase-invariants/SKILL.md`
  - **Criteria:** `python3 -m unittest discover -s tests`

- [x] **TASK-141: Trim verbose examples from caveman and ponytail skills**
  - **Goal:** Remove verbose example blocks from `skills/caveman/SKILL.md` and `skills/ponytail/SKILL.md` while preserving all core rules, NEVER constraints, and path references.
  - **Files:** `skills/caveman/SKILL.md`, `skills/ponytail/SKILL.md`
  - **Criteria:** `python3 -m unittest discover -s tests`

- [x] **TASK-142: Compact pm and scout payloads with TOON/TSV lists**
  - **Goal:** Update `scripts/pm.py` to use a 1-line status and compact TOON/TSV lists for files and titles, with unit tests in `tests/test_pm.py`.
  - **Files:** `scripts/pm.py`, `tests/test_pm.py`
  - **Criteria:** `python3 -m unittest tests/test_pm.py`

- [x] **TASK-143: Compact scout payload and strip deferred discovery items**
  - **Goal:** Update `scripts/scout.py` to use compact TOON/TSV lists for commits and gaps and strip `[DEFERRED]` entries before slicing `.amase/discovery.md`, verified by `tests/test_pm.py`.
  - **Files:** `scripts/scout.py`, `tests/test_pm.py`
  - **Criteria:** `python3 -m unittest tests/test_pm.py`

- [x] **TASK-144: Enforce reviewer cap and preserve nocompress tags**
  - **Goal:** Update `scripts/reviewer.py` to cap findings at `<=8` with compact output and add unit tests in `tests/test_reviewer.py`.
  - **Files:** `scripts/reviewer.py`, `tests/test_reviewer.py`
  - **Criteria:** `python3 -m unittest tests/test_reviewer.py`

- [x] **TASK-145: Preserve nocompress blocks in prune-prompt.py**
  - **Goal:** Update `scripts/prune-prompt.py` to preserve `<!-- nocompress -->` blocks intact during prompt pruning and verify with `tests/test_reviewer.py`.
  - **Files:** `scripts/prune-prompt.py`, `tests/test_reviewer.py`
  - **Criteria:** `python3 -m unittest tests/test_reviewer.py`

- [x] **TASK-146: Group symbols and filter noise in outline-ast**
  - **Goal:** Update `scripts/outline-ast.py --include-symbols-only` to print each file header once instead of repeating the path on every symbol line, skip private `_`-prefixed constants and `tests/` when `--target-files` and `--filter` are unset, and add unit tests in `tests/test_outline_ast.py`.
  - **Files:** `scripts/outline-ast.py`, `tests/test_outline_ast.py`
  - **Criteria:** `python3 -m unittest tests/test_outline_ast.py` exits 0.

- [x] **TASK-147: Dynamically filter and cap AST in generate-agent**
  - **Goal:** Update `scripts/generate-agent.sh` to extract file paths (`--target-files`) or module stems (`--filter`) from `TASK_DESC` instead of 7 hardcoded words, fall back if empty, and cap AST output to 80 lines by default, with unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/generate-agent.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-148: Update PM slice wording and keys in README**
  - **Goal:** Update `README.md` line 97 from `1–3 atomic` to `atomic` and line 22 to include Kilo/Mistral/OpenCode Zen while keeping total line count at or below 220 lines.
  - **Files:** `README.md`
  - **Criteria:** `grep -q "Kilo" README.md && ! grep -q "1–3 atomic" README.md && [ "$(wc -l < README.md)" -le 220 ] && ./.amase/test-gate.sh` exits 0.

- [x] **TASK-149: Deduplicate .agents/skills via symlink to skills**
  - **Goal:** Replace the duplicate tracked `.agents/skills` directory with a relative symlink to `../skills` while keeping `skills/` canonical so all scripts and `.agents/skills` paths resolve.
  - **Files:** `.agents/skills`, `.amase/test-gate.sh`
  - **Criteria:** `test -L .agents/skills && [ "$(readlink .agents/skills)" = "../skills" ] && ./.amase/test-gate.sh`

- [x] **TASK-150: Prioritize agy/gemini-4-hydrogen-low first for workers**
  - **Goal:** Update `PRO_MODELS` in `scripts/dispatch-worker.sh` to order `agy/gemini-4-hydrogen-low` (`*-low`) first before medium/high variants and add a corresponding unit test in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-151: Fix worker header Title/Goal/Files extraction**
  - **Goal:** Update `scripts/dispatch-worker.sh` to extract real `Goal` and `Files` from `BACKLOG.md` for `TASK_NAME` (with prompt file-path fallback), avoid duplicating `Goal` when equal to `Title`, and omit empty `Files`, with unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-152: Remove default notify-send alerts in amase**
  - **Goal:** Remove default `notify-send` calls from `amase` while keeping the terminal AMASE Run Summary block, and update `tests/test_cli_wiring.py` to verify.
  - **Files:** `amase`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-153: Default worker UI to detached tmux in dispatch-worker**
  - **Goal:** Update `scripts/dispatch-worker.sh` to prefer `tmux` first in terminal discovery (unless `AMASE_TERMINAL`/`TERMINAL` is set) and add a `tmux` branch in `launch_worker_ui()` using detached `new-session`/`new-window` (`-d`) in session `amase`, covered by unit tests in `tests/test_cli_wiring.py`.
  - **Files:** `scripts/dispatch-worker.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-154: Remove hardcoded /home/joao paths and fix agy models**
  - **Goal:** Update `scripts/fleet.py` to resolve `opencode`/`agy` via `shutil.which` and `os.path.expanduser` instead of `/home/joao`, fix `agy list` to `agy models` in `get_models()`, and add unit tests in `tests/test_fleet.py`.
  - **Files:** `scripts/fleet.py`, `tests/test_fleet.py`
  - **Criteria:** `python3 -m unittest tests/test_fleet.py` exits 0.

- [x] **TASK-155: Resolve opencode/agy dynamically in status.py**
  - **Goal:** Update `scripts/status.py` to resolve `opencode`/`agy` via `shutil.which` and `os.path.expanduser` instead of hardcoded `/home/joao` paths, and cover the resolution logic in `tests/test_fleet.py`.
  - **Files:** `scripts/status.py`, `tests/test_fleet.py`
  - **Criteria:** `python3 -m unittest tests/test_fleet.py` exits 0.

- [x] **TASK-156: Remove leftover sk-amase-master-key and user paths**
  - **Goal:** Update `scripts/designer.py` and `scripts/test-wiring.sh` to drop hardcoded `sk-amase-master-key` defaults and use environment variables instead.
  - **Files:** `scripts/designer.py`, `scripts/test-wiring.sh`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-157: Update example paths in run-task.sh and settle-task.sh**
  - **Goal:** Replace hardcoded user paths in `scripts/run-task.sh` and `scripts/settle-task.sh` with portable `$HOME` or dynamic path examples.
  - **Files:** `scripts/run-task.sh`, `scripts/settle-task.sh`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-158: Add unittest coverage for CLI wiring**
  - **Goal:** Add unit tests in `tests/test_cli_wiring.py` verifying that `scripts/designer.py`, `scripts/test-wiring.sh`, `scripts/run-task.sh`, and `scripts/settle-task.sh` contain no hardcoded `sk-amase-master-key` defaults or user paths.
  - **Files:** `tests/test_cli_wiring.py`
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-159: Load user ~/.amase/fleet.yaml with config/fleet.yaml fallback**
  - **Goal:** Update `scripts/fleet.py` to load `pro_runner`, `pro_models`, `free_models`, and `provider_shards` from `~/.amase/fleet.yaml` falling back to `config/fleet.yaml`, with unit tests in `tests/test_fleet.py`.
  - **Files:** `scripts/fleet.py`, `tests/test_fleet.py`
  - **Criteria:** `python3 -m unittest tests/test_fleet.py` exits 0.

- [x] **TASK-166: Implement `get_models` loader in `scripts/fleet.py`**  
  - **Goal:** Add a `get_models(runner_name)` function that reads `~/.amase/fleet.yaml` (fallback to `config/fleet.yaml`) and returns the list of models for the specified runner.  
  - **Files:** `scripts/fleet.py`  
  - **Criteria:** `python3 -c "import scripts.fleet as f; assert isinstance(f.get_models('agy'), list)"` exits 0  

- [x] **TASK-165: Add unit test for CLI wiring**  
  - **Goal:** Create `tests/test_cli_wiring.py` that invokes `dispatch-worker.sh` with each supported runner and asserts the output model list matches the data in a temporary fleet.yaml fixture.  
  - **Files:** `tests/test_cli_wiring.py`  
  - **Criteria:** `python3 -m unittest tests/test_cli_wiring.py` exits 0.

- [x] **TASK-161: Clean generic project discovery.md template**
  - **Goal:** Remove AMASE-specific "Token Optimization" and "token-saving ideas" wording from the `discovery.md` template generated by `amase init` for new projects so it only references project improvements and features.
  - **Criteria:** `amase init` generates a project-agnostic `discovery.md` without token optimization references, and `.amase/test-gate.sh` exits 0.

- [x] **TASK-162: Update default config.json persona_routing models**
  - **Goal:** Update the default `config.json` template generated by `amase init` so `persona_routing` uses the latest available AI models from the fleet configuration.
  - **Criteria:** `amase init` generates `config.json` with updated `persona_routing` models, and `.amase/test-gate.sh` exits 0.

- [x] **TASK-167: Detect active desktop/terminal environment**
  - **Goal:** Add a lightweight detection routine (in‑script or helper) that inspects `DISPLAY`, `WAYLAND_DISPLAY`, `TMUX`, `KITTY_LISTEN_ON`, `WEZTERM_UNIX_SOCKET`, `$TERMINAL` and known terminal binaries, and sets a `TERMINAL_CMD` variable accordingly.
  - **Files:** `scripts/dispatch-worker.sh`, `scripts/detect-terminal.sh`
  - **Criteria:** Running `builder_visible_tab=1 bash scripts/detect-terminal.sh` prints a non‑empty `TERMINAL_CMD` and `.amase/test-gate.sh` exits 0.

- [x] **TASK-169: Fallback to detached tmux session when no GUI terminal is available**
  - **Goal:** Extend `dispatch-worker.sh` to detect the absence of any GUI terminal (no `TERMINAL_CMD`) and automatically start a detached `tmux` session for the worker, preserving the original non‑interactive behavior.
  - **Files:** `scripts/dispatch-worker.sh`, `scripts/fallback-tmux.sh`
  - **Criteria:** In a headless environment (e.g., `DISPLAY=` and `TMUX=` unset), running `builder_visible_tab=1 bash scripts/fallback-tmux.sh` creates a new tmux session named `worker_<pid>` and `.amase/test-gate.sh` exits 0.

- [x] **TASK-170: Default USE_GUI_TAB to 1 when builder_visible_tab is true and display is available**
  - **Goal:** Update `scripts/dispatch-worker.sh` so `USE_GUI_TAB` defaults to `1` when `BUILDER_VISIBLE_TAB` is `true`, `TERMINAL_BIN` is non-empty, and `DISPLAY` or `WAYLAND_DISPLAY` is set (unless `AMASE_GUI_TAB=0` is explicitly set).
  - **Files:** `scripts/dispatch-worker.sh`
  - **Criteria:** `AMASE_GUI_TAB` is not required to open a visible terminal tab when `builder_visible_tab` is `true` and a GUI display/terminal is present, and `.amase/test-gate.sh` exits 0.

- [x] **TASK-171: Use absolute path for RUNNER_SCRIPT in dispatch-worker.sh**
  - **Goal:** Ensure `RUNNER_SCRIPT` in `scripts/dispatch-worker.sh` is an absolute path (`$WORKTREE/.amase-run.sh`) instead of a relative path (`./.worktrees/.../.amase-run.sh`), so GUI terminals like `ptyxis` with `--working-directory="$WORKTREE"` can locate and execute it.
  - **Files:** `scripts/dispatch-worker.sh`
  - **Criteria:** `RUNNER_SCRIPT` is resolved as an absolute path and `.amase/test-gate.sh` exits 0.

- [x] **TASK-175: Inject Capped ACCEPTED Decisions Slice Into PM Prompt Context**
  - **Goal:** Add a capped ACCEPTED decisions slice from `.amase/discovery.md` to the PM context alongside status, scope, files, and backlog signals in both decomposition and split prompts.
  - **Files:** scripts/pm.py, tests/test_pm.py
  - **Criteria:** grep -q ACCEPTED scripts/pm.py && python3 -m py_compile scripts/pm.py && python3 -m unittest tests.test_pm

- [x] **TASK-173: Goal-Traceable PM Tasks With Dependencies**
  - **Goal:** Extend PM task output and validation with backward-compatible Traces and Depends fields and an optional one-line Decision field for important accepted decisions so each task is goal-traceable and sequencing is explicit after TASK-172.
  - **Files:** scripts/pm.py, tests/test_pm.py
  - **Criteria:** python3 -m unittest tests.test_pm && python3 -m py_compile scripts/pm.py

- [x] **TASK-174: Stop Scout Auto-Adding Speculative Backlog Tasks**
  - **Goal:** Remove the autonomous lookahead pipeline in amase that appends Scout sanitize output directly to BACKLOG.md so speculative findings reach the backlog only through explicit reviewed amase scout --apply queuing.
  - **Files:** amase, tests/test_amase_cli.py
  - **Criteria:** bash -n amase && python3 -m unittest tests.test_amase_cli tests.test_scout

- [x] **TASK-176: Resolve FLEET_EXHAUSTED Stale-Log Failover Cascade in dispatch-worker.sh**
  - **Goal:** Scope the quota/SQLite sub-watchdog greps in the generated worker runner to `LOG_FILE` bytes appended since the current model started (per-model offset, mirroring the global-log offset) so a previous model's quota error cannot instantly kill every subsequent fleet model and spuriously record `FLEET_EXHAUSTED` (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/dispatch-worker.sh:258`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_dispatch_failover.py
  - **Criteria:** `bash -n scripts/dispatch-worker.sh && python3 -m unittest tests.test_dispatch_failover && .amase/test-gate.sh` exits 0, with tests proving a pre-seeded quota line does not trigger failover but a newly appended one does

- [x] **TASK-177: Route Designer Persona Through Policy-R-routed query_fleet**
  - **Goal:** Replace `scripts/designer.py`'s hardcoded LiteLLM localhost urllib call and `designer-fleet` default with `fleet.query_fleet(role="designer")` mirroring sentinel/scout so designer honours `.amase/config.json` `persona_routing` and the `DESIGNER_MODEL` hint instead of bypassing the model registry (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/designer.py:14`)
  - **Files:** scripts/designer.py, tests/test_designer.py
  - **Criteria:** `python3 -m py_compile scripts/designer.py && python3 -m unittest tests.test_designer && ! grep -q "localhost:4000" scripts/designer.py` exits 0

- [x] **TASK-178: Stop Generic Error Events From Poisoning the Quota Cache in dispatch-worker.sh**
  - **Goal:** Narrow the post-run quota-recording grep in the generated worker runner so only real quota/rate-limit text triggers `quota_manager.py --record`, instead of the generic `"event":"error"` alternative that currently marks a provider exhausted for the 15-minute TTL after any ordinary worker error and feeds the `FLEET_EXHAUSTED` cascade (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/dispatch-worker.sh:371`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_stream_filter.py
  - **Criteria:** `bash -n scripts/dispatch-worker.sh && python3 -m unittest tests.test_stream_filter && .amase/test-gate.sh` exits 0, with the existing `"event":"error"` source assertion in `tests/test_stream_filter.py` replaced by a check proving a generic error line does not match the quota-recording pattern while `rate_limit_exceeded`/`HTTP 429` still does

- [x] **TASK-179: Give Formatted Engine Incidents Stable, Collision-Free Task IDs**
  - **Goal:** Derive each `TASK-ENG-XX` identifier in `format_scout_tasks` from the incident grouping key (signature + script) rather than a per-invocation counter that restarts at 01, so re-running Scout while an incident stays pending does not regenerate an already-filed task ID or alias a different signature to an existing backlog entry (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/engine_incident.py:92`)
  - **Files:** scripts/engine_incident.py, tests/test_engine_incident.py
  - **Criteria:** `python3 -m py_compile scripts/engine_incident.py && python3 -m unittest tests.test_engine_incident && .amase/test-gate.sh` exits 0, with tests proving repeated formatting of the same pending incident yields the same ID and that two distinct signatures never share an ID

- [x] **TASK-180: Make Worker Fleet Exhaustion Fail Loudly With a Verifiable Syntax Check**
  - **Goal:** Replace the vacuous `py_compile ... || bash -n ...` check for `scripts/dispatch-worker.sh` with a plain `bash -n` that fails on syntax errors, so a broken dispatcher cannot hide behind `FLEET_EXHAUSTED` (`Priority`: `P0`, `Confidence`: `MEDIUM`, `Evidence`: `scripts/dispatch-worker.sh:450`, `scripts/dispatch-worker.sh:697`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_dispatch_worker.py
  - **Criteria:** `bash -n scripts/dispatch-worker.sh && python3 -m unittest tests.test_dispatch_worker && .amase/test-gate.sh` exits 0, with the test asserting that `bash -n` on a deliberately broken copy of the script exits non-zero

- [x] **TASK-181: Block Forbidden Files and Type Bypasses in Worker Worktree Pre-Commit Hook**
  - **Goal:** Install a `.git/hooks/pre-commit` in each worker worktree that rejects staged files matching the Red Zone (`as any`, `@ts-ignore`, `.env*`) before the worker burns tokens in a retry loop (`Priority`: `P1`, `Confidence`: `MEDIUM`, `Evidence`: `.amase/discovery.md` "Pre-Commit Sandboxing Hook"; worktree setup in `scripts/dispatch-worker.sh:462`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_precommit_hook.py
  - **Criteria:** `python3 -m unittest tests.test_precommit_hook && .amase/test-gate.sh` exits 0, with tests proving the hook exits non-zero when a staged file contains `@ts-ignore` or a forbidden `.env` path and exits 0 for a clean staged file

- [x] **TASK-182: Align token_audit Pruning With prune-prompt nocompress Preservation**
  - **Goal:** Make `scripts/token_audit.py` reuse or match `scripts/prune-prompt.py` behavior so `<!-- nocompress -->` blocks are preserved during savings estimates instead of being falsely counted as pruned savings (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/token_audit.py:31`, `scripts/prune-prompt.py:5`, `scripts/prune-prompt.py:29`)
  - **Files:** scripts/token_audit.py, tests/test_token_audit.py
  - **Criteria:** `python3 -m unittest tests.test_token_audit && python3 scripts/token_audit.py --strict && .amase/test-gate.sh` exits 0, with a test asserting a `<!-- nocompress -->...<!-- /nocompress -->` block is preserved unchanged and contributes zero pruning savings

- [x] **TASK-183: Enforce Prompt 3KB Token Budget in Self-Test Gate**
  - **Goal:** Run `scripts/token_audit.py --strict` from `.amase/test-gate.sh` so persona and prompt files exceeding the 3KB scope boundary fail the gate deterministically (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `.amase/test-gate.sh:35`, `scripts/token_audit.py:226`, `.amase/scope.md` "Prompt Specifications ... must stay under 3KB per file")
  - **Files:** .amase/test-gate.sh, tests/test_prompt_budget_gate.py
  - **Criteria:** `python3 -m unittest tests.test_prompt_budget_gate && .amase/test-gate.sh` exits 0, with a test proving the gate invokes `token_audit.py --strict` and exits non-zero when a prompt file exceeds `--max-bytes`

- [x] **TASK-184: Fix Worker Runner Pipeline PID/Exit Status Capture in dispatch-worker.sh**
  - **Goal:** Stop `dispatch-worker.sh` from recording the pipeline tail (`tee`/`stream_filter.py`) as `WORKER_PID`, so timeout/runner exit codes are preserved (e.g., `124` classified as `timeout`), watchdog stops kill the real worker process, and `FLEET_EXHAUSTED` incidents reflect actual model failures instead of misattributed pipeline exits (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/dispatch-worker.sh:322`, `scripts/dispatch-worker.sh:328`, `scripts/dispatch-worker.sh:336`, `scripts/dispatch-worker.sh:389`)
  - **Files:** scripts/dispatch-worker.sh, tests/test_dispatch_worker.py
  - **Criteria:** `python3 -m unittest tests.test_dispatch_worker tests.test_dispatch_failover && bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh` exits 0, with a test proving the generated runner captures the timeout/runner exit status (including `124` → `timeout`) and never treats `tee`/`stream_filter.py` as the killed worker PID

- [x] **TASK-185: Add Unit Tests for Token Extraction and Telemetry Backfill**
  - **Goal:** Cover `scripts/extract_tokens.py` DB matching, log/duration fallback heuristics, and zero-token telemetry backfill with deterministic temporary SQLite/worktree fixtures so token metrics cannot silently regress (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/extract_tokens.py:26`, `scripts/extract_tokens.py:143`, `scripts/extract_tokens.py:156`)
  - **Files:** tests/test_extract_tokens.py, scripts/extract_tokens.py
  - **Criteria:** `python3 -m unittest tests.test_extract_tokens && .amase/test-gate.sh` exits 0, with tests covering DB task-id/worktree/time-window matches, `.amase-worker.log` size fallback, duration fallback, and `backfill_telemetry` updating only zero-token rows without requiring a live OpenCode database

- [x] **TASK-ENG-9F6C59DA: Resolve FLEET_EXHAUSTED in dispatch-worker.sh**
  - **Goal:** Fix engine limitation (FLEET_EXHAUSTED) observed in project 'TASK-01': All worker fleet models failed without producing a valid git commit for TASK-01
  - **Files:** scripts/dispatch-worker.sh
  - **Criteria:** bash -n scripts/dispatch-worker.sh && .amase/test-gate.sh passes.

- [x] **TASK-186: Fix Researcher Telemetry Record Call to Match telemetry.record Signature**
  - **Goal:** Pass arguments to `record_telemetry` in `scripts/research.py` using the actual `telemetry.record(repo_dir, task_id, role, model, duration_seconds, tokens_in, tokens_out, ...)` signature so live fleet research results are not silently discarded by the broad `except` fallback, and add regression coverage proving a live result is returned and telemetry is written. (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/research.py:160`, `scripts/telemetry.py:12`)
  - **Files:** `scripts/research.py`, `tests/test_research.py`
  - **Criteria:** `python3 -m unittest tests/test_research.py && .amase/test-gate.sh` exits 0.

- [x] **TASK-187: Add Unit Tests Covering Parallel Dispatcher Task Parsing, Conflict Batching, and Dry-Run Planning**
  - **Goal:** Create focused unittest coverage for `scripts/parallel_dispatcher.py` covering `parse_pending_tasks` extraction of task IDs/titles/files/goals, conflict-safe batching in `compute_non_conflicting_batches`, and `--dry-run` exit/output so the untested parallel execution planner cannot regress silently. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/parallel_dispatcher.py:51`, `scripts/parallel_dispatcher.py:106`, `scripts/parallel_dispatcher.py:116`, `scripts/parallel_dispatcher.py:177`)
  - **Files:** `tests/test_parallel_dispatcher.py`, `scripts/parallel_dispatcher.py`
  - **Criteria:** `python3 -m unittest tests/test_parallel_dispatcher.py && .amase/test-gate.sh` exits 0.

- [x] **TASK-189: Align Legacy `run-task.sh` Worktree Pre-Commit Hook With Red-Zone and Type-Bypass Guard**
  - **Goal:** Update the inline pre-commit hook injected by `scripts/run-task.sh` to block `.env`/`.env.*` files and type bypasses (`as any`, `@ts-ignore`) in the same added-line-only, Svelte-inclusive way as `scripts/dispatch-worker.sh`, and add a regression test verifying the legacy hook blocks forbidden files and bypasses. (`Priority`: `P2`, `Confidence`: `MEDIUM`, `Evidence`: `scripts/run-task.sh:414`, `scripts/run-task.sh:429`, `scripts/dispatch-worker.sh:192`)
  - **Files:** `scripts/run-task.sh`, `tests/test_run_task.py`
  - **Criteria:** `python3 -m unittest tests/test_run_task.py && bash -n scripts/run-task.sh && .amase/test-gate.sh` exits 0.

- [x] **TASK-SEC-01: Remediate Sentinel Audit Findings**
	# AMASE Orchestrator Backlog

Autonomous task queue for improving the orchestrator itself.
The builder implements the first uncompleted task `[ ]`, verifies that `.amase/test-gate.sh` passes with exit code 0, and marks it `[x]`.

---

## Active Queue

- [x] **TASK-SEC-189B: Fix pre-commit guard deletion bypass of Red Zone files**
  - **Goal:** `--diff-filter=ACMR` at `scripts/run-task.sh:419` and `scripts/dispatch-worker.sh:204` excludes `D`, so staged deletion of `.env*`, `.amase/scope.md`, or protected manifests passes the guard (reproduced: `git rm .amase/scope.md` + commit → rc=0, no BLOCKED output). Pre-change code had no filter and covered deletions. Use `--diff-filter=ACMRD` (or drop the filter); add a deletion regression test and apply to both hook copies. (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/run-task.sh:419`, `scripts/dispatch-worker.sh:204`, `AUDIT.md`)
  - **Files:** `scripts/run-task.sh`, `scripts/dispatch-worker.sh`, `tests/test_run_task.py`
  - **Criteria:** Staged deletion of `.amase/scope.md` is blocked in both hook installers; `python3 -m unittest tests/test_run_task.py && bash -n scripts/run-task.sh && bash -n scripts/dispatch-worker.sh` exits 0.

- [x] **TASK-SEC-189: Fix pre-commit hook type-bypass guard fail-open (SIGPIPE under pipefail)**
  - **Goal:** `grep -qE` early-exit SIGPIPEs upstream `grep -v` under `set -o pipefail`, so large staged diffs containing `as any`/`@ts-ignore` pass the hook (reproduced 20000-line diff → MISSED 3/3). Remove `-q` (redirect to `/dev/null`) or materialize added lines first; apply to both hook copies; add regression test with a large staged diff. Also word-bound the `as any` pattern (`has any` false positive, `as  any` evasion). (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/run-task.sh:429`, `scripts/dispatch-worker.sh:214`, `AUDIT.md`)
  - **Files:** `scripts/run-task.sh`, `scripts/dispatch-worker.sh`, `tests/test_run_task.py`
  - **Criteria:** Large-diff regression test blocks `as any`; `python3 -m unittest tests/test_run_task.py && bash -n scripts/run-task.sh && bash -n scripts/dispatch-worker.sh` exits 0.

- [x] **TASK-190: Add Unit Tests for Telemetry and `amase stats` Formatting Helpers**
  - **Goal:** Create `tests/test_stats.py` covering `format_duration` boundaries (seconds/minutes/hours), `format_table_rows` field formatting and commit truncation, `compute_role_summary` aggregation, and `print_tables` empty/role ordering behavior so `amase stats` formatting is regression-protected. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/stats.py:16`, `scripts/stats.py:30`, `scripts/stats.py:51`, `amase:242`)
  - **Files:** `tests/test_stats.py`
  - **Criteria:** `python3 -m unittest tests/test_stats.py && .amase/test-gate.sh` exits 0.

- [x] **TASK-192: Sync stale test-wiring pre-commit hook with hardened guards and fix premature exit**
  - **Goal:** Replace the embedded hook in `scripts/test-wiring.sh` with the hardened added-line type-bypass and Red Zone (including `.env*` and deletions) logic used by dispatch/run-task and remove the stray heredoc `exit 0` so `chmod +x` and simulator verification steps actually run. (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/test-wiring.sh:106`, `scripts/test-wiring.sh:116`, `scripts/test-wiring.sh:119`, `scripts/test-wiring.sh:127`, `scripts/dispatch-worker.sh:214`)
  - **Files:** `scripts/test-wiring.sh`, `tests/test_precommit_hook.py`
  - **Criteria:** `bash -n scripts/test-wiring.sh && python3 -m unittest tests.test_precommit_hook && .amase/test-gate.sh` exits 0.

- [x] **TASK-193: Report schema v3 in init-project.sh heal and init status messages**
  - **Goal:** Update the stale `(schema v2)` summary output in `scripts/init-project.sh` to report `(schema v3)` so CLI status matches the config written by the v3 builder, and assert the output in tests. (`Priority`: `P2`, `Confidence`: `HIGH`, `Evidence`: `scripts/init-project.sh:279`, `scripts/init-project.sh:281`, `scripts/init-project.sh:21`)
  - **Files:** `scripts/init-project.sh`, `tests/test_cli_wiring.py`
  - **Criteria:** `bash -n scripts/init-project.sh && python3 -m unittest tests.test_cli_wiring && .amase/test-gate.sh` exits 0.

- [x] **TASK-197: Remove auto-release from backlog completion branch**
  - **Goal:** Remove the automatic `release.py` invocation when the backlog is exhausted, preserve explicit `amase release` modes, add completed-backlog regression coverage, and correct release wording in the README.
  - **Files:** `amase`, `tests/test_amase_cli.py`, `tests/test_cli_wiring.py`, `README.md`
  - **Depends:** none
  - **Traces:** TASK-196 failed; split step 1 (remove auto-release trigger).
  - **Decision:** Only the completion-branch call is removed; explicit release paths stay as they are. Clear inherited `AMASE_ONCE` in both summary-loop subprocess tests in `tests/test_cli_wiring.py`.
  - **Criteria:** `bash -n amase && python3 -m unittest tests.test_amase_cli tests.test_cli_wiring && .amase/test-gate.sh` exits 0.
