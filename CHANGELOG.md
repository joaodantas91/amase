# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]
### Added
- feat(TASK-175): completed by opencode-go/deepseek-v4.1-flash#high
- feat(TASK-173): completed by opencode-go/glm-5.3-flash#high
- feat(TASK-174): completed by opencode-go/deepseek-v4.1-flash#high
- feat(TASK-176): completed by opencode-go/deepseek-v4.1-flash#high
- feat(TASK-177): route designer persona through policy-routed query_fleet
- feat(TASK-179): derive TASK-ENG ids from incident grouping key
- feat(TASK-181): install worker pre-commit hook blocking forbidden files and type bypasses
- feat(TASK-183): enforce prompt 3KB budget in self-test gate

### Changed
- chore(TASK-178): mark task complete
- test(TASK-185): cover extract_tokens DB matching, fallback heuristics, telemetry backfill
- test(TASK-187): add parallel dispatcher parsing, batching, and dry-run tests
- test(TASK-ENG-9F6C59DA): verify dispatch worktree validation fails fast
- test(TASK-190): add stats and telemetry helper unit tests

### Fixed
- fix(TASK-180): fail loudly on dispatcher syntax errors with plain bash -n
- fix(TASK-ENG-01): scope post-run quota recording to per-model log bytes
- fix(TASK-182): align token_audit pruning with prune-prompt nocompress preservation
- fix(TASK-184): capture worker runner PID and exit status from timeout
- fix(TASK-ENG-9F6C59DA): harden dispatch worktree validation, commit detection, and auto-commit failure handling
- fix(TASK-186): match researcher telemetry.record call to telemetry.record signature
- fix(TASK-189): align legacy worktree pre-commit guard with red-zone and type-bypass rules
- fix(TASK-SEC-01): harden pre-commit type-bypass guards
- fix(TASK-SEC-189B): block staged deletion of Red Zone files in pre-commit guards
- fix(TASK-SEC-189): harden pre-commit type-bypass guards against pipefail fail-open
- fix(TASK-192): sync test-wiring pre-commit hook with hardened guards
- fix(TASK-ENG-9F6C59DA): stop false FLEET_EXHAUSTED on settled worktrees
- fix(TASK-193): report schema v3 in init-project.sh heal and init status messages
- fix(TASK-197): remove automatic release on backlog completion

## [4.0.1] - 2026-12-17
### Fixed
- Restored visible worker terminal tabs by default when `ui.builder_visible_tab` is true and a display/terminal is available, including AI/orchestrator non-TTY calls; each worker gets one titled tab with progress and auto-closes on completion.
- Headless mode remains controlled by `ui.builder_visible_tab: false`, `amase --headless`/`--no-gui`, or `AMASE_GUI_TAB=0`.

## [4.0.0] - 2026-12-17
### Fixed
- Restored non-interactive TTY guard for worker GUI tabs: workers called from agent/automation subshells no longer open terminal tabs unless `AMASE_GUI_TAB=1` is explicit.
### Added
- Provider-/runner-agnostic model registry (`scripts/model_registry.py`) discovering models and metadata from OpenCode (`/api/model` + `models`), agy, and Ollama.
- Model metadata overlay for runner, provider, tier, cost, context, capabilities, and effort variants.
- Routing policy schema v3 (`routing.prefer`, `routing.allow_tiers`, `routing.allow_fallbacks`, `routing.max_cost_per_task_usd`, `models`, `persona_routing`).
- OpenCode model effort selection via `provider/model#effort` (for example `opencode-go/deepseek-v4.1-flash#high`), validated against discovered variants.
- `amase models` listing/filtering (`--tier`, `--provider`, `--role`, `--json`, `--refresh`) with cost/context/efforts.
- USD cost estimation from registry pricing in settlement telemetry and `amase stats`.

### Changed
- BREAKING: config schema v3 replaces v2 `model_tier`; v2 configs now fail hard with backup/init guidance instead of auto-migrating.
- Worker dispatch, persona runners, and parallel dispatcher resolve models through registry + routing policy; no hardcoded model fleets, `agy`-only Pro tier, or personal paths.
- Quota cooldowns are model-level by default; provider-wide cooldowns require explicit opt-in.
- `fleet.yaml` aliases remain supported as an optional provider catalog; legacy free-model fallback uses registry discovery.

### Removed
- v2 config compatibility, hardcoded `FREE_MODELS`/`PROVIDER_SHARDS`/`PRO_MODELS` lists, and Antigravity-only Pro defaults.

## [3.10.1] - 2026-12-17
### Fixed
- fix(TASK-171): use absolute path for RUNNER_SCRIPT in dispatch-worker.sh

## [3.10.0] - 2026-12-17
### Added
- feat(TASK-170): completed by agy/gemini-4-hydrogen-medium

## [3.9.0] - 2026-12-17
### Fixed
- fix(TASK-154): resolve opencode/agy via shutil.which/expanduser and fix agy models
- fix(TASK-155): resolve opencode and agy dynamically in status.py
- fix(TASK-156): remove hardcoded sk-amase-master-key defaults

### Changed
- chore(TASK-157): update example paths in run-task.sh and settle-task.sh
- test(TASK-158): add unittest coverage for CLI wiring
- test(TASK-166): verify get_models loader in scripts/fleet.py
- test(TASK-165): add CLI wiring unit test for dispatch-worker.sh runners and fleet.yaml fixture
- chore(TASK-161): clean generic project discovery.md template
- test(TASK-169): verify detached tmux fallback when no GUI terminal is available

### Added
- feat(TASK-159): load ~/.amase/fleet.yaml with config/fleet.yaml fallback
- feat(TASK-160): completed by nvidia/nvidia/nemotron-3.5-lightning-30b-a3b
- feat(TASK-162): update default config.json persona_routing models
- feat(TASK-167): detect active desktop/terminal environment

## [3.8.0] - 2026-12-05
### Added
- feat(TASK-153): completed by agy/gemini-4-hydrogen-low

## [3.7.1] - 2026-12-05
### Fixed
- fix(TASK-151): extract worker header Goal and Files from BACKLOG.md
- fix(TASK-152): remove default notify-send alerts in amase

## [3.7.0] - 2026-12-05
### Added
- feat(TASK-150): prioritize agy/gemini-4-hydrogen-low first for workers

## [3.6.1] - 2026-12-05
### Changed
- chore(TASK-149): deduplicate .agents/skills via symlink to ../skills

## [3.6.0] - 2026-12-05
### Added
- feat(TASK-146): group symbols and filter noise in outline-ast
- feat(TASK-147): dynamically filter and cap AST in generate-agent

### Changed
- docs(TASK-148): update PM slice wording and free-fleet keys in README

## [3.5.0] - 2026-12-05
### Added
- feat(TASK-138): optimize generate-agent prefix cache, DSL boundaries, and local retrospectives
- feat(TASK-139): gate ui-ux-pro-max skill and deduplicate worktree skills
- feat(TASK-142): compact pm status and TOON/TSV prompt lists
- feat(TASK-143): compact scout commits and gaps with TOON lists
- feat(TASK-144): enforce reviewer findings cap and compact output
- feat(TASK-145): preserve nocompress blocks in prune-prompt.py

### Changed
- chore(TASK-140): sync amase-invariants and trim skill boilerplate
- chore(TASK-141): trim verbose examples from caveman and ponytail skills

## [3.4.1] - 2026-12-05
### Changed
- chore(TASK-135): ignore and untrack .amase/failures artifacts
- test(TASK-136): isolate failure tests to tempdir

### Fixed
- fix(TASK-137): reject .amase/failures commits in settle-task

## [3.4.0] - 2026-12-05
### Added
- feat(TASK-132): print task description header in worker terminal
- feat(TASK-133): completed by agy/gemini-4-hydrogen-medium
- feat(TASK-134): add end-of-run summary and notify-send alert in amase

## [3.3.0] - 2026-12-05
### Added
- feat(TASK-125): build defer manager module and unit tests
- feat(TASK-126): completed by agy/gemini-4-hydrogen-medium
- feat(TASK-127): wire amase defer CLI command and update README

### Changed
- test(TASK-128): add defer CLI wiring tests

## [3.2.0] - 2026-12-05
### Added
- feat(TASK-01): enforce monotonic task IDs across archive and counter
- feat(TASK-02): sync scout task numbering with monotonic counter

## [3.1.0] - 2026-12-04
### Added
- feat(TASK-01): add MIT LICENSE, reviewer README rule, and dynamic version tests

### Changed
- docs(TASK-02): simplify README and remove stale LiteLLM references
- test(TASK-05): verify CLI flags and License in README
- test(TASK-06): verify README is 220 lines or fewer
- test(TASK-03): enforce dynamic README sync and LICENSE check

## [3.0.0] - 2026-12-04
<!-- Target: v3.0.0 -->

### Breaking
- Removed LiteLLM proxy dependency in favor of direct free-fleet provider routing.

### Added
- Exposed `amase sentinel`, `amase review`, and `amase scout` CLI subcommands.
- Added standalone SemVer release helper (`scripts/release.py`).
- feat(TASK-04): wire amase release subcommand and auto-release loop hook

## [2.2.0] - 2026-12-04

### Added
- Baseline AMASE v2.2.0 orchestrator release.
