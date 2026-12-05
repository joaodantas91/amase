#!/usr/bin/env bash
# ==============================================================================
# AMASE Agent Generator & Capability Envelope
# Synthesizes a role-bounded, scope-fenced agent prompt from .amase/scope.md
# ==============================================================================
set -euo pipefail

ORCHESTRATOR_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

usage() {
  echo "Usage: $0 --repo <repo_path> --role <builder|pm|scout|sentinel|designer|reviewer|coordinator> [--task <task_desc>]"
  exit 1
}

REPO_PATH=""
ROLE=""
TASK_DESC=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo)
      REPO_PATH="$2"
      shift 2
      ;;
    --role)
      ROLE="$2"
      shift 2
      ;;
    --task)
      TASK_DESC="$2"
      shift 2
      ;;
    *)
      usage
      ;;
  esac
done

if [[ -z "$REPO_PATH" || -z "$ROLE" ]]; then
  usage
fi

SCOPE_FILE="$REPO_PATH/.amase/scope.md"
PERSONA_FILE="$ORCHESTRATOR_DIR/personas/$ROLE.md"

if [[ ! -f "$PERSONA_FILE" ]]; then
  echo "[-] Unknown persona role: $ROLE"
  exit 1
fi

SCOPE_CONTENT=""
if [[ -f "$SCOPE_FILE" ]]; then
  SCOPE_CONTENT=$(cat "$SCOPE_FILE" | python3 "$ORCHESTRATOR_DIR/scripts/prune-prompt.py")
else
  SCOPE_CONTENT="Standard AMASE Rules: zero dependency creep, zero raw hex colors, zero 'as any'."
fi

PERSONA_CONTENT=$(cat "$PERSONA_FILE" | python3 "$ORCHESTRATOR_DIR/scripts/prune-prompt.py")

cat <<EOF
# AMASE Scoped Agent: $ROLE

## PROJECT SCOPE BOUNDARIES (MANDATORY & ENFORCED):
$SCOPE_CONTENT

## ROLE DIRECTIVES ($ROLE):
$PERSONA_CONTENT

EOF

# Check local repo retrospective flight recorder for adaptive learned guardrails
LOCAL_RETRO="$REPO_PATH/.amase/retrospectives.jsonl"
ADAPTIVE_GUARDRAILS=()

has_retro_sig() {
  local sig="$1"
  if [[ -f "$LOCAL_RETRO" ]] && grep -qE "\"failure_signature\"[[:space:]]*:[[:space:]]*\"$sig\"" "$LOCAL_RETRO" 2>/dev/null; then
    return 0
  fi
  return 1
}

if has_retro_sig "CONTEXT_BLOAT"; then
  ADAPTIVE_GUARDRAILS+=("- [ADAPTIVE GUARDRAIL: CONTEXT_BLOAT PREVIOUSLY DETECTED] Do NOT scan directories or read files outside the files explicitly listed in the active task.")
fi
if has_retro_sig "COMPILER_ERROR"; then
  ADAPTIVE_GUARDRAILS+=("- [ADAPTIVE GUARDRAIL: COMPILER_ERROR PREVIOUSLY DETECTED] Always verify types and run local test suite before committing.")
fi
if has_retro_sig "SOCKET_STALL"; then
  ADAPTIVE_GUARDRAILS+=("- [ADAPTIVE GUARDRAIL: SOCKET_STALL PREVIOUSLY DETECTED] Do not run interactive or long-running commands that block standard input.")
fi
if has_retro_sig "MODEL_ABORT"; then
  ADAPTIVE_GUARDRAILS+=("- [ADAPTIVE GUARDRAIL: ZERO COMMIT DETECTED PREVIOUSLY] You MUST make a git commit before exiting. If the requested feature is already implemented, add or expand a unit test verifying the criteria and commit.")
fi
if has_retro_sig "EMPTY_DIFF"; then
  ADAPTIVE_GUARDRAILS+=("- [ADAPTIVE GUARDRAIL: EMPTY DIFF DETECTED PREVIOUSLY] You MUST modify functional source files (e.g. in src/, lib/) or test files (tests/). Settlement gate strictly rejects commits modifying only governance or metadata files (.amase-*, .md).")
fi

MANIFEST_FILE=""
if [[ -f "$REPO_PATH/package.json" ]]; then
  MANIFEST_FILE="package.json"
elif [[ -f "$REPO_PATH/Cargo.toml" ]]; then
  MANIFEST_FILE="Cargo.toml"
elif [[ -f "$REPO_PATH/pyproject.toml" ]]; then
  MANIFEST_FILE="pyproject.toml"
elif [[ -f "$REPO_PATH/requirements.txt" ]]; then
  MANIFEST_FILE="requirements.txt"
elif [[ -f "$REPO_PATH/go.mod" ]]; then
  MANIFEST_FILE="go.mod"
fi

# Static role boundaries (prefix-cacheable)
if [[ "$ROLE" == "builder" ]]; then
  cat <<EOF
## BUILDER BOUNDARIES:
- ONLY: edit task-relevant source/test/prompt files (commits touching only .amase-*, BACKLOG.md, AUDIT.md fail settlement).
- NEVER: modify ${MANIFEST_FILE:-dependency manifests}, add unapproved packages, or touch .amase/scope.md.
- GATE: .amase/test-gate.sh exit 0 before commit; update all shared-type consumers.
EOF
elif [[ "$ROLE" == "pm" ]]; then
  cat <<EOF
## PROJECT MANAGER BOUNDARIES:
- PERMISSIONS: Strictly Read-Only across application source and test files.
- FORBIDDEN: NEVER modify source code, tests/, dependency manifests, or .amase/scope.md.
- OUTPUT: Decompose objectives into 1-3 atomic, scope-compliant TASK-XX blocks for BACKLOG.md.
- GATE: Ground every file target in real repository paths and include deterministic verification criteria.
EOF
elif [[ "$ROLE" == "scout" ]]; then
  cat <<EOF
## SCOUT BOUNDARIES:
- PERMISSIONS: Strictly Read-Only across the codebase.
- FORBIDDEN: NEVER write, modify, or commit code in application source or tests/.
- OUTPUT: Write only structured proposals to .amase/discovery.md.
- GATE: Every discovered vertical slice must verify compliance with .amase/scope.md.
EOF
elif [[ "$ROLE" == "sentinel" ]]; then
  cat <<EOF
## SENTINEL BOUNDARIES:
- PERMISSIONS: Strictly Read-Only on git diffs (git diff HEAD~1..HEAD).
- FORBIDDEN: NEVER modify application code.
- OUTPUT: Write vulnerability & invariant audits to AUDIT.md.
EOF
elif [[ "$ROLE" == "designer" ]]; then
  cat <<EOF
## DESIGNER BOUNDARIES:
- PERMISSIONS: Strictly Read-Only across application source and test files.
- FORBIDDEN: NEVER modify application code or .amase/scope.md.
- OUTPUT: Produce structured UX findings and ergonomic TASK-UI-XX specs aligned with project tokens when present.
EOF
elif [[ "$ROLE" == "reviewer" ]]; then
  cat <<EOF
## REVIEWER BOUNDARIES:
- PERMISSIONS: Review completed branch changes against quality, type-safety, and token invariants.
- GATE: Reject trivial/cosmetic tests and unapproved dependency creep; verify .amase/test-gate.sh passes.
EOF
elif [[ "$ROLE" == "coordinator" ]]; then
  cat <<EOF
## COORDINATOR BOUNDARIES:
- PERMISSIONS: Supervise via amase CLI (amase status, amase task, amase config, amase run).
- FORBIDDEN: NEVER directly edit source files, tests/, or .amase/scope.md.
EOF
fi

# Dynamic context sections (after static prefix for LLM prefix cache reuse)
cat <<EOF

Timestamp: $(date -Iseconds)
Target Project: $REPO_PATH
EOF

# Inject AST symbol outline into the agent prompt
AST_SCRIPT="$ORCHESTRATOR_DIR/scripts/outline-ast.py"
if [[ -f "$AST_SCRIPT" ]]; then
  FILTER_MODE=""
  FILTER_VAL=""
  if [[ -n "$TASK_DESC" ]]; then
    IFS=$'\t' read -r FILTER_MODE FILTER_VAL < <(
      python3 - "$TASK_DESC" "$REPO_PATH" <<'PY' 2>/dev/null || true
import os, re, sys

task_desc = sys.argv[1]
repo_path = sys.argv[2]

source_exts = (
    "py|pyi|js|mjs|cjs|jsx|ts|tsx|mts|cts|go|rs|java|kt|kts|scala|"
    "cs|swift|c|h|cc|cpp|cxx|hpp|m|mm|php|rb|sh|bash"
)
path_re = re.compile(
    r"(?<![:/\w.-])"
    r"((?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\.[A-Za-z0-9]{1,8}"
    rf"|[A-Za-z0-9_.-]+\.(?:{source_exts}))"
    r"(?![\w.-])"
)
paths = []
seen = set()
for m in path_re.finditer(task_desc):
    p = m.group(1).lstrip("./")
    if p and p not in seen:
        seen.add(p)
        paths.append(p)

if paths:
    print("target-files\t" + ",".join(paths))
    sys.exit(0)

cleaned = re.sub(r"\b[A-Z]+-\d+\b", " ", task_desc)
stopwords = {
    "the", "and", "for", "with", "from", "into", "that", "this", "when", "where",
    "task", "fix", "add", "update", "implement", "refactor", "remove", "delete",
    "create", "make", "use", "using", "via", "cap", "ast", "code", "file", "files",
    "test", "tests", "unit", "line", "lines", "default", "empty", "fall", "back",
    "instead", "only", "all", "new", "old", "check", "verify", "ensure", "run",
    "dynamically", "dynamic", "filter", "filtering", "extract", "module", "stems",
    "improve", "handle", "support", "based", "before", "after", "within", "without",
}

tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9_-]{2,}", cleaned)
candidates = [t for t in tokens if t.lower() not in stopwords and not t.isdigit()]

if not candidates:
    sys.exit(0)

repo_stems = set()
skip_dirs = {".git", "node_modules", ".worktrees", "__pycache__", ".venv", "venv"}
if os.path.isdir(repo_path):
    for root, dirs, files in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in skip_dirs and not d.startswith(".")]
        for f in files:
            stem = os.path.splitext(f)[0].lower()
            if stem:
                repo_stems.add(stem)

def rank(tok):
    low = tok.lower()
    in_repo = 1 if low in repo_stems else 0
    has_sep = 1 if ("-" in tok or "_" in tok) else 0
    return (in_repo, has_sep, len(tok))

best = max(candidates, key=rank)
print("filter\t" + best)
PY
    ) || true
  fi

  FILTER_ARGS=()
  if [[ "$FILTER_MODE" == "target-files" && -n "$FILTER_VAL" ]]; then
    FILTER_ARGS=("--target-files" "$FILTER_VAL")
  elif [[ "$FILTER_MODE" == "filter" && -n "$FILTER_VAL" ]]; then
    FILTER_ARGS=("--filter" "$FILTER_VAL")
  fi

  AST_MAX_LINES=80
  if has_retro_sig "CONTEXT_BLOAT"; then
    AST_MAX_LINES=50
  fi

  AST_OUTPUT=""
  if [[ -d "$REPO_PATH" ]]; then
    if [[ "${#FILTER_ARGS[@]}" -gt 0 ]]; then
      AST_OUTPUT=$(cd "$REPO_PATH" && python3 "$AST_SCRIPT" . --include-symbols-only "${FILTER_ARGS[@]}" 2>/dev/null | head -n "$AST_MAX_LINES") || true
    fi
    if [[ -z "$AST_OUTPUT" ]]; then
      AST_OUTPUT=$(cd "$REPO_PATH" && python3 "$AST_SCRIPT" . --include-symbols-only 2>/dev/null | head -n "$AST_MAX_LINES") || true
    fi
  fi
  if [[ -n "$AST_OUTPUT" ]]; then
    echo ""
    echo "## CODEBASE AST SYMBOL MAP"
    printf '%s\n' "$AST_OUTPUT"
  fi
fi

if [[ "${#ADAPTIVE_GUARDRAILS[@]}" -gt 0 ]]; then
  echo ""
  echo "## ADAPTIVE EXPERIENCE GUARDRAILS (LEARNED FROM RECENT FAILURES):"
  for g in "${ADAPTIVE_GUARDRAILS[@]}"; do
    echo "$g"
  done
fi

# UI Design System & Token Context Injection for UI tasks
if [[ "$ROLE" == "builder" ]] && echo "$TASK_DESC" | grep -qiE "ui|ux|style|css|svelte|vue|component|button|form|input|popup|options|modal|bar|layout|theme|color"; then
  TOKEN_FILE=""
  for candidate in "$REPO_PATH/src/styles/tokens.css" "$REPO_PATH/styles/tokens.css" "$REPO_PATH/src/tokens.css" "$REPO_PATH/src/styles/variables.css" "$REPO_PATH/styles/variables.css"; do
    if [[ -f "$candidate" ]]; then
      TOKEN_FILE="$candidate"
      break
    fi
  done

  echo ""
  cat <<EOF
## DESIGN SYSTEM & UI INVARIANTS (MANDATORY):
- ACTIVE UI TASK: You are modifying user interface elements.
- ZERO RAW HEX COLORS: Never hardcode raw hex colors (#fff, #1e293b, etc.) or arbitrary pixel margins in markup.
- MINIMUM CLICK TARGET: All interactive buttons and inputs must have at least 44x44px touch targets.
- RESPONSIVE LAYOUT: Never introduce horizontal viewport overflows or overlapping controls.
EOF

  if [[ -n "$TOKEN_FILE" ]]; then
    TOKEN_EXCERPT=$(grep -E '^\s*--' "$TOKEN_FILE" 2>/dev/null | head -n 30 || true)
    if [[ -n "$TOKEN_EXCERPT" ]]; then
      echo "- STANDARD CSS VARIABLES (from $(basename "$TOKEN_FILE")):"
      printf '%s\n' "$TOKEN_EXCERPT"
    fi
  fi
fi

if [[ "$ROLE" == "builder" ]]; then
  cat <<EOF

ACTIVE TASK TO IMPLEMENT:
$TASK_DESC
EOF
elif [[ "$ROLE" == "pm" ]] && [[ -n "$TASK_DESC" ]]; then
  cat <<EOF

ACTIVE OBJECTIVE TO DECOMPOSE:
$TASK_DESC
EOF
fi
