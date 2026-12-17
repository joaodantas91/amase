#!/usr/bin/env bash
# ==============================================================================
# AMASE Deterministic One-Click Settlement Script
# Verifies a task worktree (test gate + forbidden-file audit), merges
# feature/<task_id> into main, marks the task [x] in BACKLOG.md, and prunes
# the worktree.
# ==============================================================================
set -euo pipefail

ORCHESTRATOR_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

usage() {
  echo "Usage: $0 --repo <path> --task <task_id>"
  echo "Example: $0 --repo /path/to/repo --task TASK-01"
  exit 1
}

TARGET_REPO=""
TASK_ID=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo)
      TARGET_REPO="$2"
      shift 2
      ;;
    --task)
      TASK_ID="$2"
      shift 2
      ;;
    *)
      if [[ -z "$TASK_ID" ]]; then
        TASK_ID="$1"
        shift
      else
        usage
      fi
      ;;
  esac
done

if [[ -z "$TARGET_REPO" ]] && [[ -n "$TASK_ID" ]]; then
  # Default: find the parent git repo from the worktree path
  if git -C "$(pwd)" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    TARGET_REPO="$(git -C "$(pwd)" rev-parse --show-toplevel)"
  else
    TARGET_REPO="$(pwd)"
  fi
fi

if [[ -z "$TARGET_REPO" || -z "$TASK_ID" ]]; then
  usage
fi

if ! git -C "$TARGET_REPO" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "[-] Error: $TARGET_REPO is not a git repository."
  exit 1
fi

BRANCH_NAME="feature/$TASK_ID"
  if git -C "$TARGET_REPO" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    WORKTREE_PATH="$(git -C "$TARGET_REPO" rev-parse --show-toplevel)/.worktrees/$TASK_ID"
  else
    WORKTREE_PATH="$TARGET_REPO/.worktrees/$TASK_ID"
  fi
BACKLOG_FILE="$TARGET_REPO/BACKLOG.md"
AUDIT_FILE="$TARGET_REPO/AUDIT.md"
FAILURE_DIR="$TARGET_REPO/.amase/failures"
FAILURE_REASON_FILE="$FAILURE_DIR/$TASK_ID.reason"
FAILURE_LOG_FILE="$FAILURE_DIR/$TASK_ID.log"
FAILURE_COUNT_FILE="$FAILURE_DIR/$TASK_ID.count"
PTYXIS_BIN='/usr/bin/ptyxis'

record_settlement_failure() {
  local sig="$1"
  local reason="$2"
  local detail="${3:-}"
  mkdir -p "$FAILURE_DIR"
  printf "%s\n" "$reason" > "$FAILURE_REASON_FILE"
  if [[ -f "$detail" ]]; then
    cp "$detail" "$FAILURE_LOG_FILE"
  elif [[ -n "$detail" ]]; then
    printf "%s\n" "$detail" > "$FAILURE_LOG_FILE"
  else
    printf "%s\n" "$reason" > "$FAILURE_LOG_FILE"
  fi
  local prev_cnt=0
  if [[ -f "$FAILURE_COUNT_FILE" ]]; then
    prev_cnt=$(cat "$FAILURE_COUNT_FILE" 2>/dev/null || echo 0)
    [[ "$prev_cnt" =~ ^[0-9]+$ ]] || prev_cnt=0
  fi
  local next_cnt=$((prev_cnt + 1))
  cp "$FAILURE_LOG_FILE" "$FAILURE_DIR/$TASK_ID.attempt-$next_cnt.log"
  echo "$next_cnt" > "$FAILURE_COUNT_FILE"
  if [[ -f "$ORCHESTRATOR_DIR/scripts/diagnose-failure.py" ]]; then
    python3 "$ORCHESTRATOR_DIR/scripts/diagnose-failure.py" "$TARGET_REPO" "$TASK_ID" "${META_MODEL:-unknown}" "" 0 "$sig" "$reason" 2>/dev/null || true
  fi
}

run_worktree_gate() {
  local label="$1"
  shift
  local gate_stdout gate_stderr gate_log gate_status gate_err next_cnt
  gate_stdout=$(mktemp /tmp/amase-settle-stdout.XXXXXX)
  gate_stderr=$(mktemp /tmp/amase-settle-stderr.XXXXXX)
  if (cd "$WORKTREE_PATH" && ./.amase/test-gate.sh "$@") >"$gate_stdout" 2>"$gate_stderr"; then
    gate_status=0
  else
    gate_status=$?
  fi
  cat "$gate_stdout"
  cat "$gate_stderr" >&2
  if [[ "$gate_status" -ne 0 ]]; then
    next_cnt=$(cat "$FAILURE_COUNT_FILE" 2>/dev/null || echo 0)
    [[ "$next_cnt" =~ ^[0-9]+$ ]] || next_cnt=0
    next_cnt=$((next_cnt + 1))
    gate_log="$FAILURE_DIR/$TASK_ID.attempt-$next_cnt.log"
    mkdir -p "$FAILURE_DIR"
    {
      echo "=== stdout ==="
      cat "$gate_stdout"
      echo "=== stderr ==="
      cat "$gate_stderr"
    } > "$gate_log"
    gate_err=$(grep -iE "error|fail|syntax|exception|assert|traceback|not executable" "$gate_log" | tail -n 12 | tr '\n' ' ' | sed 's/  */ /g; s/^ //; s/ $//' | cut -c1-1200 || true)
    [[ -z "$gate_err" ]] && gate_err=$(tail -n 12 "$gate_log" | tr '\n' ' ' | sed 's/  */ /g; s/^ //; s/ $//' | cut -c1-1200 || true)
    local reason="$label failed in worktree. Full stdout/stderr: $gate_log"
    [[ -n "$gate_err" ]] && reason+="; excerpt: $gate_err"
    echo "[-] $reason" >&2
    record_settlement_failure "COMPILER_ERROR" "$reason" "$gate_log"
    rm -f "$gate_stdout" "$gate_stderr"
    exit 1
  fi
  rm -f "$gate_stdout" "$gate_stderr"
}

echo "========================================================"
echo " AMASE Deterministic One-Click Settlement"
echo " Target Repo: $TARGET_REPO"
echo " Task ID:     $TASK_ID"
echo " Branch:      $BRANCH_NAME"
echo " Worktree:    $WORKTREE_PATH"
echo "========================================================"

# Read task metadata for telemetry ledger (before worktree is pruned).
META_FILE="$WORKTREE_PATH/.amase-task-meta.json"
META_MODEL="unknown"
META_START="$(date +%s)"
if [[ -f "$META_FILE" ]]; then
  META_READ=$(python3 - "$META_FILE" <<'PY'
import json, sys
try:
    d = json.load(open(sys.argv[1]))
    print(d.get("model", "unknown"), d.get("start_time", 0))
except Exception:
    print("unknown", 0)
PY
)
  META_MODEL="${META_READ%% *}"
  META_START="${META_READ##* }"
fi
[[ -z "$META_MODEL" || "$META_MODEL" == "null" ]] && META_MODEL="unknown"
if ! [[ "$META_START" =~ ^[0-9]+$ ]] || [[ "$META_START" == "0" ]]; then
  META_START="$(date +%s)"
fi

# 1. Run .amase/test-gate.sh in the worktree. Exit 1 on failure.
if [[ ! -x "$WORKTREE_PATH/.amase/test-gate.sh" ]]; then
  REASON=".amase/test-gate.sh not found or not executable in $WORKTREE_PATH"
  echo "[-] Error: $REASON"
  record_settlement_failure "TEST_GATE_MISSING" "$REASON"
  exit 1
fi
echo "[+] Running targeted test gate in worktree..."
run_worktree_gate "Targeted test gate" --diff-only
echo "[+] Running full .amase/test-gate.sh in worktree..."
run_worktree_gate "Test gate"
echo "[+] Test gate passed."

# 2. Audit git diff between main and HEAD (worktree branch) for changes and forbidden files.
echo "[+] Auditing git diff main..$BRANCH_NAME for changes and forbidden files/patterns..."
CHANGED_FILES=$(git -C "$TARGET_REPO" diff --name-only "main..$BRANCH_NAME" 2>/dev/null || true)
DIFF_CONTENT=$(git -C "$TARGET_REPO" diff "main..$BRANCH_NAME" 2>/dev/null || true)

if [[ -z "$CHANGED_FILES" ]]; then
  REASON="No commits or changes found on $BRANCH_NAME"
  echo "[-] Settlement Error: $REASON. Nothing to settle."
  record_settlement_failure "EMPTY_DIFF" "$REASON"
  exit 1
fi

# Reject empty governance-only commits (e.g. only .amase-rules.md, BACKLOG.md, .amase-task-meta.json, etc.)
# Functional prompt engineering files (personas/*.md, prompts/*.md) are valid code changes.
SOURCE_CHANGES=$(echo "$CHANGED_FILES" | grep -vE '^\.amase/|^\.amase-|\.amase_|telemetry\.jsonl|^(BACKLOG|AUDIT|README|ROADMAP|AGENTS|CHANGELOG)\.md$' || true)
if [[ -z "$SOURCE_CHANGES" ]]; then
  MOD_LIST=$(echo "$CHANGED_FILES" | tr '\n' ' ' | sed 's/ *$//')
  REASON="Empty diff: only internal governance/metadata files modified ($MOD_LIST)"
  echo "[-] Settlement Error: No functional source or test code changes found on $BRANCH_NAME."
  echo "[-] Only internal governance/metadata files were modified: $MOD_LIST"
  echo "[-] Rejecting empty settlement. Worker must implement actual code changes."
  record_settlement_failure "EMPTY_DIFF" "$REASON"
  exit 1
fi

if echo "$CHANGED_FILES" | grep -qE '^\.amase/scope\.md$'; then
  REASON="Forbidden file changed: .amase/scope.md"
  echo "[-] $REASON"
  record_settlement_failure "FORBIDDEN_FILE" "$REASON"
  exit 1
fi

if echo "$CHANGED_FILES" | grep -qE '(^|/)\.env$'; then
  REASON="Forbidden file changed: .env cannot be committed to git"
  echo "[-] $REASON"
  record_settlement_failure "FORBIDDEN_FILE" "$REASON"
  exit 1
fi

if echo "$CHANGED_FILES" | grep -qE '(^|/)\.amase/failures/'; then
  REASON="Forbidden runtime artifact committed: .amase/failures/ cannot be committed to git"
  echo "[-] $REASON"
  record_settlement_failure "FORBIDDEN_FILE" "$REASON"
  exit 1
fi

echo "[+] Diff audit clean ($CHANGED_FILES)."

# 3. Merge feature/<task_id> into main.
echo "[+] Merging $BRANCH_NAME into main..."
git -C "$TARGET_REPO" checkout main >/dev/null 2>&1
if ! git -C "$TARGET_REPO" merge --ff-only "$BRANCH_NAME" >/dev/null 2>&1; then
  echo "[-] Fast-forward merge failed; trying normal merge..."
  MERGE_ERR=$(git -C "$TARGET_REPO" merge "$BRANCH_NAME" 2>&1 >/dev/null) || {
    MERGE_ERR_SHORT=$(echo "$MERGE_ERR" | tail -n 3 | tr '\n' ' ' | sed 's/  */ /g; s/^ //; s/ $//' | cut -c1-160 || true)
    REASON="Merge $BRANCH_NAME into main failed${MERGE_ERR_SHORT:+: $MERGE_ERR_SHORT}"
    echo "[-] $REASON"
    record_settlement_failure "MERGE_CONFLICT" "$REASON" "$MERGE_ERR"
    exit 1
  }
fi
echo "[+] Merged $BRANCH_NAME into main."

# Record changelog entry under [Unreleased] from the merged task commit.
if [[ -f "$ORCHESTRATOR_DIR/scripts/release.py" ]]; then
  echo "[+] Recording changelog entry for $TASK_ID..."
  TASK_COMMIT_MSG="$(git -C "$TARGET_REPO" log -1 --pretty=%s "$BRANCH_NAME" 2>/dev/null || true)"
  RELEASE_ARGS=(--repo "$TARGET_REPO" --task "$TASK_ID")
  if [[ -n "$TASK_COMMIT_MSG" ]]; then
    RELEASE_ARGS+=(--message "$TASK_COMMIT_MSG")
  fi
  python3 "$ORCHESTRATOR_DIR"/scripts/release.py record-unreleased "${RELEASE_ARGS[@]}" \
    || echo "[-] Warning: Changelog recording failed, continuing settlement."
  if [[ -f "$TARGET_REPO/CHANGELOG.md" ]]; then
    git -C "$TARGET_REPO" add "$TARGET_REPO/CHANGELOG.md"
    git -C "$TARGET_REPO" -c user.name="AMASE Settle" -c user.email="settle@amase.local" \
      commit -m "chore(settle): record $TASK_ID in CHANGELOG.md" >/dev/null 2>&1 || true
  fi
fi

# --- Post-merge invariant violation check ---
echo "[+] Running post-merge invariant violation check..."
INV_DIFF="$DIFF_CONTENT"

INV_FOUND=0

# Check for raw hex colors in .svelte/.vue/css files
if echo "$CHANGED_FILES" | grep -qE '\.(svelte|vue|css|scss|html)' && echo "$INV_DIFF" | grep -E '^\+[^+]' | grep -qE '#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?'; then
  echo "[!] Invariant violation: raw hex color found in added UI styles."
  INV_FOUND=1
fi

# Check for 'as any' or '@ts-ignore' in .ts/.tsx files
if echo "$CHANGED_FILES" | grep -qE '\.(ts|tsx)' && echo "$INV_DIFF" | grep -E '^\+[^+]' | grep -qE "as any|@ts-ignore"; then
  echo "[!] Invariant violation: 'as any' or '@ts-ignore' found in added TypeScript code."
  INV_FOUND=1
fi

# Automated UI Validation Check when UI files are touched
UI_TOUCHED=$(echo "$CHANGED_FILES" | grep -E '\.(svelte|vue|css|scss|html|jsx|tsx)$|entrypoints/' || true)
if [[ -n "$UI_TOUCHED" ]]; then
  CONFIG_FILE="$TARGET_REPO/.amase/config.json"
  [[ ! -f "$CONFIG_FILE" ]] && CONFIG_FILE="$ORCHESTRATOR_DIR/.amase/config.json"
  TARGET_URL=$(jq -r '.ui.target_url // empty' "$CONFIG_FILE" 2>/dev/null || true)

  if [[ -z "$TARGET_URL" ]]; then
    for static_html in "$TARGET_REPO/.output/chrome-mv3/popup.html" "$TARGET_REPO/.output/chrome-mv3/options.html" "$TARGET_REPO/dist/index.html" "$TARGET_REPO/build/index.html"; do
      if [[ -f "$static_html" ]]; then
        TARGET_URL="file://$static_html"
        break
      fi
    done
  fi

  if [[ -n "$TARGET_URL" && -f "$ORCHESTRATOR_DIR/scripts/ui_validator.py" ]]; then
    echo "[+] UI files modified ($UI_TOUCHED). Running automated UI validation audit on $TARGET_URL..."
    UI_REPORT=$(python3 "$ORCHESTRATOR_DIR/scripts/ui_validator.py" "$TARGET_URL" 2>&1 || true)
    echo "$UI_REPORT"
    if echo "$UI_REPORT" | grep -q "\[UI FAIL\]"; then
      echo "[!] UI Validator detected layout or runtime violations."
      INV_FOUND=1
      if [[ -f "$AUDIT_FILE" ]]; then
        echo "---" >> "$AUDIT_FILE"
        echo "UI Automation Audit Violations:" >> "$AUDIT_FILE"
        echo "$UI_REPORT" >> "$AUDIT_FILE"
      fi
    fi
  fi
fi

if [[ "$INV_FOUND" -eq 1 ]]; then
  echo "[+] Prepending TASK-INV-01 to BACKLOG.md for remediation..."
  if [[ -f "$BACKLOG_FILE" ]]; then
    sed -i "1s/^/- [ ] **TASK-INV-01: Remediate invariant and UI violations**\n/" "$BACKLOG_FILE"
  fi
  # Write findings to AUDIT.md
  if [[ -f "$AUDIT_FILE" ]]; then
    echo "[+] Appending invariant violations to AUDIT.md..."
    echo "---" >> "$AUDIT_FILE"
    echo "Invariant violations detected post-merge:" >> "$AUDIT_FILE"
    if echo "$CHANGED_FILES" | grep -qE '\.(svelte|vue|css|scss|html)'; then
      echo "- Raw hex color found in UI styles." >> "$AUDIT_FILE"
    fi
    if echo "$CHANGED_FILES" | grep -qE '\.(ts|tsx)'; then
      echo "- 'as any' or '@ts-ignore' found in TypeScript code." >> "$AUDIT_FILE"
    fi
  fi
else
  echo "[+] Sentinel invariant check clean: no invariant violations detected."
fi

BACKLOG_FILE="$TARGET_REPO/BACKLOG.md"

# 4. Run sentinel security audit on the merged codebase.
echo "[+] Running sentinel security audit..."
AUDIT_FILE="$TARGET_REPO/AUDIT.md"

# Check if sentinel_visible_tab is enabled in config
SENTINEL_VISIBLE=$(jq -r '.ui.sentinel_visible_tab // false' "$ORCHESTRATOR_DIR/.amase/config.json" 2>/dev/null || echo "false")

# Universal Terminal Discovery
TERMINAL_BIN=""
if [[ -n "${AMASE_TERMINAL:-}" ]] && command -v "$AMASE_TERMINAL" >/dev/null 2>&1; then
  TERMINAL_BIN=$(command -v "$AMASE_TERMINAL")
elif [[ -n "${TERMINAL:-}" ]] && command -v "$TERMINAL" >/dev/null 2>&1; then
  TERMINAL_BIN=$(command -v "$TERMINAL")
else
  for term in ptyxis gnome-terminal kitty alacritty wezterm konsole x-terminal-emulator xterm; do
    if command -v "$term" >/dev/null 2>&1; then
      TERMINAL_BIN=$(command -v "$term")
      break
    fi
  done
fi

if [[ "$SENTINEL_VISIBLE" == "true" ]] && [[ -n "$TERMINAL_BIN" ]] && [[ -n "${DISPLAY:-${WAYLAND_DISPLAY:-}}" ]]; then
  DONE_FLAG="$ORCHESTRATOR_DIR/.amase/sentinel_done"
  mkdir -p "$(dirname "$DONE_FLAG")"
  rm -f "$DONE_FLAG"

  SENTINEL_CMD="python3 '$ORCHESTRATOR_DIR/scripts/sentinel.py' '$TARGET_REPO' 2>&1 | tee '$AUDIT_FILE'; touch '$DONE_FLAG'; sleep 2"
  term_name=$(basename "$TERMINAL_BIN")
  case "$term_name" in
    ptyxis)
      if ! "$TERMINAL_BIN" --tab --working-directory="$TARGET_REPO" --title="AMASE: Sentinel Audit" -- bash -c "$SENTINEL_CMD" 2>/dev/null; then
        "$TERMINAL_BIN" --new-window --working-directory="$TARGET_REPO" --title="AMASE: Sentinel Audit" -- bash -c "$SENTINEL_CMD" &
      fi
      ;;
    gnome-terminal)
      "$TERMINAL_BIN" --tab --working-directory="$TARGET_REPO" --title="AMASE: Sentinel Audit" -- bash -c "$SENTINEL_CMD" 2>/dev/null || \
      "$TERMINAL_BIN" --window --working-directory="$TARGET_REPO" --title="AMASE: Sentinel Audit" -- bash -c "$SENTINEL_CMD" &
      ;;
    kitty)
      "$TERMINAL_BIN" --directory="$TARGET_REPO" --title="AMASE: Sentinel Audit" bash -c "$SENTINEL_CMD" &
      ;;
    alacritty)
      "$TERMINAL_BIN" --working-directory="$TARGET_REPO" --title="AMASE: Sentinel Audit" -e bash -c "$SENTINEL_CMD" &
      ;;
    wezterm)
      "$TERMINAL_BIN" start --cwd "$TARGET_REPO" -- bash -c "$SENTINEL_CMD" &
      ;;
    konsole)
      "$TERMINAL_BIN" --workdir="$TARGET_REPO" -p "tabtitle=AMASE: Sentinel Audit" -e bash -c "$SENTINEL_CMD" &
      ;;
    *)
      bash -c "$SENTINEL_CMD" &
      ;;
  esac

  # Wait for DONE_FLAG (polling sleep 2, up to 300s)
  TIMEOUT=300
  ELAPSED=0
  while [[ $ELAPSED -lt $TIMEOUT ]]; do
    sleep 2
    ELAPSED=$((ELAPSED + 2))
    [[ -f "$DONE_FLAG" ]] && break
  done
  rm -f "$DONE_FLAG"

  SENTINEL_OUTPUT=$(cat "$AUDIT_FILE" 2>/dev/null || true)
else
  SENTINEL_OUTPUT=$(python3 "$ORCHESTRATOR_DIR/scripts/sentinel.py" "$TARGET_REPO" 2>&1) || true
  echo "$SENTINEL_OUTPUT" > "$AUDIT_FILE"
fi

if echo "$SENTINEL_OUTPUT" | grep -qE '^[*-] \[(CRITICAL|HIGH)\]'; then
  echo "[!] Sentinel detected [CRITICAL] or [HIGH] vulnerability!"
  echo "[+] Prepending TASK-SEC-01 to BACKLOG.md for remediation..."
  if [[ -f "$BACKLOG_FILE" ]]; then
    sed -i "1s/^/- [ ] **TASK-SEC-01: Remediate Sentinel Audit Findings**\n/" "$BACKLOG_FILE"
  fi
else
  echo "[+] Sentinel audit clean: no critical/high vulnerabilities detected."
fi

# Commit AUDIT.md if it was created and contains output
if [[ -f "$AUDIT_FILE" ]] && [[ -s "$AUDIT_FILE" ]]; then
  echo "[+] Committing AUDIT.md..."
  git -C "$TARGET_REPO" add "$AUDIT_FILE"
  git -C "$TARGET_REPO" -c user.name="AMASE Settle" -c user.email="settle@amase.local" \
    commit -m "chore(settle): add sentinel audit output to AUDIT.md" >/dev/null 2>&1 || true
fi

# 5. Mark the task as [x] in BACKLOG.md, archive completed tasks, and commit on main.
if [[ -f "$BACKLOG_FILE" ]]; then
  echo "[+] Marking $TASK_ID as [x] in BACKLOG.md..."
  sed -i "s/^\(- \[ \] \*\*$TASK_ID:\)/- [x] **$TASK_ID:/" "$BACKLOG_FILE"
  if [[ -f "$ORCHESTRATOR_DIR/scripts/archive_backlog.py" ]]; then
    echo "[+] Archiving completed tasks from BACKLOG.md..."
    python3 "$ORCHESTRATOR_DIR/scripts/archive_backlog.py" --repo "$TARGET_REPO" || echo "[-] Warning: Backlog archival failed, continuing settlement."
  fi
  git -C "$TARGET_REPO" add "$BACKLOG_FILE"
  if [[ -f "$TARGET_REPO/BACKLOG_ARCHIVE.md" ]]; then
    git -C "$TARGET_REPO" add "$TARGET_REPO/BACKLOG_ARCHIVE.md"
  fi
  git -C "$TARGET_REPO" -c user.name="AMASE Settle" -c user.email="settle@amase.local" \
    commit -m "chore(settle): mark $TASK_ID as [x] in BACKLOG.md" >/dev/null 2>&1 || true
  echo "[+] BACKLOG.md updated."
else
  echo "[-] Warning: BACKLOG.md not found at $BACKLOG_FILE"
fi

# Extract token metrics (agy JSON log first, then OpenCode SQLite + heuristic fallback) before pruning
TOKENS_IN=0
TOKENS_OUT=0
WORKER_LOG="$WORKTREE_PATH/.amase-worker.log"
if [[ -f "$WORKER_LOG" && -f "$ORCHESTRATOR_DIR/scripts/fleet.py" ]]; then
  TOKEN_PAIR=$(python3 - "$ORCHESTRATOR_DIR/scripts" "$WORKER_LOG" <<'PY' 2>/dev/null || echo "0 0"
import sys
sys.path.insert(0, sys.argv[1])
from fleet import parse_agy_json_output
with open(sys.argv[2], "r", encoding="utf-8", errors="replace") as f:
    _, tin, tout = parse_agy_json_output(f.read())
print(f"{tin} {tout}")
PY
  )
  TOKENS_IN="${TOKEN_PAIR%% *}"
  TOKENS_OUT="${TOKEN_PAIR##* }"
fi
[[ ! "$TOKENS_IN" =~ ^[0-9]+$ ]] && TOKENS_IN=0
[[ ! "$TOKENS_OUT" =~ ^[0-9]+$ ]] && TOKENS_OUT=0

if [[ "$META_MODEL" != agy/* ]] && [[ "$TOKENS_IN" -eq 0 && "$TOKENS_OUT" -eq 0 ]] && [[ -f "$ORCHESTRATOR_DIR/scripts/extract_tokens.py" ]]; then
  TOKEN_PAIR=$(python3 "$ORCHESTRATOR_DIR/scripts/extract_tokens.py" \
    --repo "$TARGET_REPO" \
    --task "$TASK_ID" \
    --worktree "$WORKTREE_PATH" \
    --start-time "$META_START" 2>/dev/null || echo "0 0")
  TOKENS_IN="${TOKEN_PAIR%% *}"
  TOKENS_OUT="${TOKEN_PAIR##* }"
fi
[[ -z "$TOKENS_IN" || ! "$TOKENS_IN" =~ ^[0-9]+$ || "$TOKENS_IN" -eq 0 ]] && TOKENS_IN=3500
[[ -z "$TOKENS_OUT" || ! "$TOKENS_OUT" =~ ^[0-9]+$ || "$TOKENS_OUT" -eq 0 ]] && TOKENS_OUT=450

# 5. Prune the worktree.
echo "[+] Pruning worktree $WORKTREE_PATH..."
git -C "$TARGET_REPO" worktree remove --force "$WORKTREE_PATH" 2>/dev/null || rm -rf "$WORKTREE_PATH"
git -C "$TARGET_REPO" worktree prune >/dev/null 2>&1 || true
echo "[+] Worktree pruned."

# Record telemetry ledger entry.
echo "[+] Recording telemetry..."
CURRENT_TIME="$(date +%s)"
DURATION_SECONDS=$((CURRENT_TIME - META_START))
COMMIT_HASH="$(git -C "$TARGET_REPO" rev-parse HEAD)"

COST_USD="0.000000"
if [[ -f "$ORCHESTRATOR_DIR/scripts/model_registry.py" ]]; then
  COST_USD=$(python3 "$ORCHESTRATOR_DIR/scripts/model_registry.py" --config "$TARGET_REPO/.amase/config.json" cost --model "$META_MODEL" --tokens-in "$TOKENS_IN" --tokens-out "$TOKENS_OUT" 2>/dev/null || echo "0.000000")
fi
[[ "$COST_USD" =~ ^[0-9]+(\.[0-9]+)?$ ]] || COST_USD="0.000000"
python3 "$ORCHESTRATOR_DIR/scripts/telemetry.py" "$TARGET_REPO" "$TASK_ID" "builder" "$META_MODEL" "$DURATION_SECONDS" "$TOKENS_IN" "$TOKENS_OUT" "$COMMIT_HASH" "$COST_USD" "settled"
echo "[+] Telemetry recorded."

# Record successful task completion to flight recorder (~/.amase/retrospectives.jsonl)
python3 "$ORCHESTRATOR_DIR/scripts/diagnose-failure.py" "$TARGET_REPO" "$TASK_ID" "$META_MODEL" "" "$DURATION_SECONDS" "SUCCESS" 2>/dev/null || true
rm -f "$FAILURE_REASON_FILE" "$FAILURE_LOG_FILE" "$FAILURE_COUNT_FILE"

echo "========================================================"
echo "[+] Settlement complete for $TASK_ID."
echo "========================================================"
