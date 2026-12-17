# AMASE Orchestrator Scope & Governance Boundaries

Core Invariant: **MAXIMUM TOKEN DIET AND POLICY-ROUTED MODELS**.
The orchestrator must remain ultra-lightweight, keep costs predictable through routing policy, and enforce strict boundaries.

## 1. Allowed Scope (Green Zone)
- **Automation Scripts:** Bash scripts in `scripts/` (`run-task.sh`, `dispatch-worker.sh`, `generate-agent.sh`, `settle-task.sh`).
- **Python Personas & Runners:** Python scripts in `scripts/` (`scout.py`, `sentinel.py`, `designer.py`).
- **Prompt Specifications:** Markdown files in `personas/` and `prompts/` (must stay under 3KB per file).
- **Model Registry & Routing:** `scripts/model_registry.py`, `scripts/fleet.py`, `scripts/quota_manager.py`, `config/fleet.yaml`, and `.amase/config.json` (provider-agnostic discovery, tiers, efforts, costs).
- **Test Gate & Validation:** `.amase/test-gate.sh` and test suites.

## 2. Strictly Forbidden (Red Zone)
- **NO Hardcoded Model/Provider Lock-in:** Workers must honor the project routing policy and model registry. Select models and effort variants in `.amase/config.json`, not via hardcoded provider assumptions in scripts.
- **NO Hardcoded Secrets:** Never commit real API keys or tokens. Use environment variables.
- **NO Context Bloat:** Keep prompts dense and terse (CHISLE / CAVEMAN). Never dump full git histories into prompts.
- **NO Heavy Runtimes:** No heavy frameworks, no bloated node_modules inside orchestrator core. Pure Bash, Python standard library, and lightweight CLIs.
