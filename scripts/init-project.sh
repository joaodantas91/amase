#!/usr/bin/env bash
# ==============================================================================
# AMASE Universal Project Scaffolder & Auto-Healer
# Auto-detects project type, initializes or heals .amase governance files.
# Usage:
#   scripts/init-project.sh [dir] [--heal]
# ==============================================================================
set -euo pipefail

IS_HEAL=0
TARGET_DIR="."

for arg in "$@"; do
  if [[ "$arg" == "--heal" ]]; then
    IS_HEAL=1
  elif [[ "$arg" != -* ]]; then
    TARGET_DIR="$arg"
  fi
done

if [[ ! -d "$TARGET_DIR" ]]; then
  mkdir -p "$TARGET_DIR"
fi
TARGET_DIR="$(cd "$TARGET_DIR" && pwd)"

PROJECT_TYPE="unknown"
if [[ -f "$TARGET_DIR/package.json" ]]; then
  PROJECT_TYPE="node"
elif [[ -f "$TARGET_DIR/pyproject.toml" || -f "$TARGET_DIR/requirements.txt" ]]; then
  PROJECT_TYPE="python"
elif [[ -f "$TARGET_DIR/Cargo.toml" ]]; then
  PROJECT_TYPE="rust"
elif [[ -f "$TARGET_DIR/go.mod" ]]; then
  PROJECT_TYPE="go"
fi

mkdir -p "$TARGET_DIR/.amase"

# 1. Config Auto-Heal / Generate (Schema Version 3)
CONFIG_FILE="$TARGET_DIR/.amase/config.json"
python3 - "$CONFIG_FILE" <<'PYCONFIG'
import json, os, sys

cfg_path = sys.argv[1]
defaults = {
    'schema_version': 3,
    'mode': 'autonomous',
    'concurrency': 'sequential',
    'routing': {
        'prefer': 'free',
        'allow_tiers': ['free'],
        'allow_fallbacks': True,
        'max_cost_per_task_usd': None,
    },
    'models': {},
    'ui': {
        'builder_visible_tab': True,
        'target_url': '',
    },
    'discovery': {
        'enabled': True,
        'max_slices': 2,
    },
    'persona_routing': {
        'builder': [],
        'pm': [],
        'scout': [],
        'sentinel': [],
        'designer': [],
        'reviewer': [],
    },
}

if os.path.exists(cfg_path):
    try:
        with open(cfg_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as exc:
        sys.stderr.write(f"[-] Failed to parse {cfg_path}: {exc}\n")
        sys.exit(1)
    if not isinstance(data, dict):
        sys.stderr.write(f"[-] Invalid config {cfg_path}: expected JSON object\n")
        sys.exit(1)
    version = data.get('schema_version')
    if version != 3:
        sys.stderr.write(
            f"[-] Unsupported config schema v{version} in {cfg_path}; AMASE requires schema v3. "
            f"Back up the old file (e.g. mv {cfg_path} {cfg_path}.v2.bak) and rerun 'amase init'.\n"
        )
        sys.exit(1)
else:
    data = {}

def merge_defaults(target, source):
    for key, value in source.items():
        if key not in target:
            target[key] = value
        elif isinstance(value, dict) and isinstance(target.get(key), dict):
            merge_defaults(target[key], value)

merge_defaults(data, defaults)
data['schema_version'] = 3
with open(cfg_path, 'w', encoding='utf-8') as f:
    json.dump(data, f, indent=2)
PYCONFIG

# 2. Scope file (never overwrite existing)
if [[ ! -f "$TARGET_DIR/.amase/scope.md" ]]; then
  cat > "$TARGET_DIR/.amase/scope.md" <<'SCOPE'
# AMASE Project Scope & Governance Boundaries

Core Invariant: **MAXIMUM TOKEN DIET ($0 WORKER FLEET)**.

## 1. Allowed Scope (Green Zone)
- Application source and tests relevant to the task.
- Automation scripts in `scripts/`.
- Prompt specifications in `personas/` and `prompts/`.
- Test gate and validation in `.amase/test-gate.sh`.

## 2. Strictly Forbidden (Red Zone)
- **NO Hardcoded Model/Provider Lock-in:** Respect the configured routing policy; select models in `.amase/config.json` rather than hardcoding provider assumptions in scripts.
- **NO Hardcoded Secrets:** Never commit real API keys or tokens. Use environment variables.
- **NO Context Bloat:** Keep prompts dense and terse. Never dump full git histories into prompts.
- **NO Heavy Runtimes:** Prefer standard libraries. No unnecessary dependencies.
- **NO Type Bypasses:** Never use type assertions or ignore directives.
- **NO Scope Edits:** Never modify `.amase/scope.md`.
SCOPE
fi

# 3. Discovery file (never overwrite existing)
if [[ ! -f "$TARGET_DIR/.amase/discovery.md" ]]; then
  cat > "$TARGET_DIR/.amase/discovery.md" <<'DISCOVERY'
# Discovery Inbox

Staging area for discovered project improvements and features.

---

## Active Proposals

(none yet)
DISCOVERY
fi

# 4. Test gate file (generate only if missing)
if [[ ! -f "$TARGET_DIR/.amase/test-gate.sh" ]]; then
  case "$PROJECT_TYPE" in
    node)
      cat > "$TARGET_DIR/.amase/test-gate.sh" <<'GATE'
#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

echo "[+] Running AMASE Test Gate (Node)..."

if command -v bun >/dev/null 2>&1; then
  if grep -q '"test"[[:space:]]*:' package.json 2>/dev/null; then
    bun run test
  else
    bun test
  fi
else
  npm test
fi

# Optional UI Fast-Gate
UI_TARGET="${AMASE_UI_URL:-}"
if [[ -z "$UI_TARGET" && -f ".amase/config.json" ]]; then
  UI_TARGET=$(jq -r '.ui.target_url // empty' ".amase/config.json" 2>/dev/null || true)
fi
if [[ -n "$UI_TARGET" ]] && command -v amase >/dev/null 2>&1; then
  echo "[+] Running AMASE UI Fast-Gate on $UI_TARGET..."
  amase ui-check "$UI_TARGET"
fi
GATE
      ;;
    python)
      cat > "$TARGET_DIR/.amase/test-gate.sh" <<'GATE'
#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

echo "[+] Running AMASE Test Gate (Python)..."

if command -v pytest >/dev/null 2>&1; then
  pytest
else
  python3 -m pytest
fi
GATE
      ;;
    rust)
      cat > "$TARGET_DIR/.amase/test-gate.sh" <<'GATE'
#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

echo "[+] Running AMASE Test Gate (Rust)..."
cargo test
GATE
      ;;
    go)
      cat > "$TARGET_DIR/.amase/test-gate.sh" <<'GATE'
#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

echo "[+] Running AMASE Test Gate (Go)..."
go test ./...
GATE
      ;;
    *)
      cat > "$TARGET_DIR/.amase/test-gate.sh" <<'GATE'
#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

echo "[+] Running AMASE Test Gate (unknown project type)..."
echo "[!] No recognized project type detected; nothing to run."
GATE
      ;;
  esac
fi

chmod +x "$TARGET_DIR/.amase/test-gate.sh"

# 5. Universal AGENTS.md in project root (standard for all AI tools: Claude Code, OpenCode, Cursor, Antigravity)
AGENTS_FILE="$TARGET_DIR/AGENTS.md"
if [[ ! -f "$AGENTS_FILE" ]]; then
  cat > "$AGENTS_FILE" <<'AGENTS'
# Project AI Protocol (AMASE Orchestrator)

When an AI assistant or coordinator is opened in this repository:

1. **Hard Barrier — Zero Direct Code Edits or Local Execution:**
   - **NEVER** create, edit, or delete source files, `tests/`, dependency manifests, or `.amase/scope.md` directly in the assistant/coordinator session.
   - **NEVER** run project build, install, lint, or test commands directly, or grep codebase internals during triage.
   - **External CLI Only:** AMASE is an external CLI binary (`amase` or `~/.local/bin/amase`). Always invoke it via `run_command` in the terminal and do not emulate workers.
   - All implementation, refactoring, testing, and debugging are executed exclusively by child worker personas via the configured routed model fleet in isolated git worktrees (`.worktrees/<TASK-ID>`).

2. **One-Command Autonomous Execution:**
   - **Inspect Status:** Run `amase status` for project type, `BACKLOG.md` state, worktrees, and fleet health (`amase doctor` if degraded).
   - **Shape Tasks:** Run `amase task "<goal>"` to route objectives through Project Manager (`pm`) into atomic `BACKLOG.md` slices.
   - **Execute Tasks:** Run `amase` (or `amase run`, `amase --once`, `amase parallel`) in the terminal. Use `amase abort <TASK-ID>` to clean stalled worktrees.
   - **DO NOT** read internal orchestrator scripts (`run-task.sh`, `settle-task.sh`, `amase` source) or manually commit files. AMASE handles governance auto-healing, git auto-syncing, worker dispatching ($0 models), `.amase/test-gate.sh` verification (exit 0), sequential git settlement, and post-merge Sentinel security audits (`AUDIT.md`) autonomously.

3. **Orchestrator Invariants:**
   - **CAVEMAN**: Terse, factual updates. Zero conversational filler or pleasantries.
   - **PONYTAIL**: Minimal working diffs, YAGNI, standard library first.
   - **CHISLE**: Strict context hygiene. Never paste full logs, diffs, or file dumps.
   - **SECURITY GATE**: Unresolved `[CRITICAL]`/`[HIGH]` `AUDIT.md` items (`TASK-SEC-*`) take priority over feature work.
AGENTS
elif ! grep -q "amase status" "$AGENTS_FILE" 2>/dev/null; then
  TMP_AGENTS=$(mktemp)
  cat > "$TMP_AGENTS" <<'AGENTS'
# AMASE Coordinator Protocol
When an AI assistant or coordinator is opened in this repository:
- Run `amase status` to inspect project and backlog state (`amase doctor` if degraded).
- Run `amase task "<goal>"` to shape new objectives into `BACKLOG.md`, and `amase` (or `amase run`) to execute tasks autonomously.
- NEVER modify code, run tests directly, or grep internals in the coordinator session; AMASE is an external CLI binary (`amase`). Child workers execute in isolated worktrees via the configured routed model fleet.
- Invariants: **CAVEMAN** (terse updates), **PONYTAIL** (minimal diffs, YAGNI), **CHISLE** (strict context hygiene).

AGENTS
  cat "$AGENTS_FILE" >> "$TMP_AGENTS"
  mv "$TMP_AGENTS" "$AGENTS_FILE"
fi

if [[ "$IS_HEAL" -eq 1 ]]; then
  echo "[+] AMASE governance healed in $TARGET_DIR (schema v2)"
else
  echo "[+] AMASE initialized in $TARGET_DIR (schema v2)"
  echo "[+] Detected project type: $PROJECT_TYPE"
  echo "[+] Governance ready: AGENTS.md, .amase/config.json, .amase/scope.md, .amase/discovery.md, .amase/test-gate.sh"
fi

# 6. Ensure AMASE runtime artifacts are gitignored
GITIGNORE_FILE="$TARGET_DIR/.gitignore"
touch "$GITIGNORE_FILE"
for pattern in ".amase-*" ".amase_*" ".amase/failures/"; do
  if ! grep -qFx "$pattern" "$GITIGNORE_FILE" 2>/dev/null; then
    [[ -s "$GITIGNORE_FILE" && -n "$(tail -c1 "$GITIGNORE_FILE" 2>/dev/null)" ]] && echo "" >> "$GITIGNORE_FILE"
    echo "$pattern" >> "$GITIGNORE_FILE"
  fi
done
