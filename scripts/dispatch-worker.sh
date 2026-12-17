#!/usr/bin/env bash
# ==============================================================================
# AMASE Worker Dispatcher (Single Dedicated Tab & Watchdog)
# - Opens EXACTLY ONE tab per task in Terminal (Ptyxis).
# - Handles model failovers internally in that single tab.
# - Auto-closes the tab upon task completion.
# - Polls for fresh git commit and settles automatically.
# ==============================================================================
set -euo pipefail

WORKTREE="${1:-}"
TASK_PROMPT="${2:-}"
REQUESTED_MODEL="${3:-}"

if [[ -z "$WORKTREE" || -z "$TASK_PROMPT" ]]; then
  echo "Usage: $0 <worktree-path> <prompt> [model]"
  exit 1
fi

ORCHESTRATOR_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Fail-fast worktree validation (TASK-ENG-9F6C59DA).
# Root cause of the FLEET_EXHAUSTED incident: dispatch was invoked with a worktree
# path nested inside another worktree (repo/.worktrees/TASK-01/.worktrees/TASK-01).
# Every fleet model then "failed" against an invalid workspace and the incident was
# misrecorded as FLEET_EXHAUSTED, burning the whole fleet and poisoning telemetry.
# Refuse such dispatches before any model runs and record a distinct WORKTREE_INVALID
# signature so FLEET_EXHAUSTED only ever means a genuine fleet failure.
validate_worker_worktree() {
  local wt="$1"
  if [[ ! -d "$wt" ]]; then
    echo "Worktree directory does not exist: $wt (run-task.sh failed before dispatch?)" >&2
    return 1
  fi
  if [[ "$wt" == *"/.worktrees/"*"/.worktrees/"* ]]; then
    echo "Refusing nested dispatch: $wt lies inside another AMASE worktree. Run 'amase' from the repository root, not from inside a worktree." >&2
    return 1
  fi
  if ! git -C "$wt" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Worktree is not a git repository (not a valid git work tree): $wt (dispatching here would silently fail every fleet model)" >&2
    return 1
  fi
  return 0
}

reject_invalid_dispatch() {
  local reason="$1"
  local task_name parent_repo
  task_name="$(basename "$WORKTREE")"
  parent_repo="$(cd "$(dirname "$(dirname "$WORKTREE")")" 2>/dev/null && pwd || true)"
  if [[ -n "$parent_repo" && -d "$parent_repo" ]]; then
    mkdir -p "$parent_repo/.amase/failures" 2>/dev/null || true
    printf '%s\n' "WORKTREE_INVALID: ${reason%%$'\n'*}" > "$parent_repo/.amase/failures/$task_name.reason" 2>/dev/null || true
  fi
  python3 "$ORCHESTRATOR_DIR/scripts/engine_incident.py" --record \
    --script "scripts/dispatch-worker.sh" --signature "WORKTREE_INVALID" \
    --message "Refused dispatch: ${reason%%$'\n'*}" --project "$WORKTREE" 2>/dev/null || true
}

if ! WORKTREE_INVALID_REASON="$(validate_worker_worktree "$WORKTREE" 2>&1)"; then
  printf '[-] %s\n' "$WORKTREE_INVALID_REASON" >&2
  reject_invalid_dispatch "$WORKTREE_INVALID_REASON"
  exit 2
fi

OPENCODE_BIN="${OPENCODE_BIN:-$(command -v opencode || echo "$HOME/.bun/bin/opencode")}"
AGY_BIN="${AGY_BIN:-$(command -v agy || echo "$HOME/.local/bin/agy")}"
OPENCODE_TIMEOUT_SECONDS="${AMASE_OPENCODE_TIMEOUT_SECONDS:-600}"
STALL_TIMEOUT_SECONDS="${AMASE_WORKER_STALL_SECONDS:-300}"
if [[ ! "$OPENCODE_TIMEOUT_SECONDS" =~ ^[1-9][0-9]*$ ]]; then
  echo "[!] Invalid AMASE_OPENCODE_TIMEOUT_SECONDS='$OPENCODE_TIMEOUT_SECONDS'; using 600."
  OPENCODE_TIMEOUT_SECONDS=600
fi
if [[ ! "$STALL_TIMEOUT_SECONDS" =~ ^[1-9][0-9]*$ ]]; then
  echo "[!] Invalid AMASE_WORKER_STALL_SECONDS='$STALL_TIMEOUT_SECONDS'; using 300."
  STALL_TIMEOUT_SECONDS=300
fi
export AMASE_OPENCODE_TIMEOUT_SECONDS="$OPENCODE_TIMEOUT_SECONDS"
export AMASE_WORKER_STALL_SECONDS="$STALL_TIMEOUT_SECONDS"

# Universal Terminal Discovery (supports any Linux desktop environment)
# shellcheck source=scripts/detect-terminal.sh
source "$ORCHESTRATOR_DIR/scripts/detect-terminal.sh"
detect_terminal_cmd
TERMINAL_BIN="$TERMINAL_CMD"

# Read config from worktree
CONFIG_FILE="$WORKTREE/.amase/config.json"
BUILDER_VISIBLE_TAB=true
if [ -f "$CONFIG_FILE" ]; then
  BUILDER_VISIBLE_TAB=$(jq -r 'if .ui.builder_visible_tab != null then .ui.builder_visible_tab else true end' "$CONFIG_FILE" 2>/dev/null || echo "true")
fi

# Default USE_GUI_TAB to 1 when builder_visible_tab is true, a terminal is available, and a display exists (works for AI/orchestrator calls; AMASE_GUI_TAB=0 or --headless disables)
if [[ "${AMASE_GUI_TAB:-}" == "0" ]]; then
  USE_GUI_TAB=0
elif [[ "$BUILDER_VISIBLE_TAB" == "false" ]]; then
  USE_GUI_TAB=0
elif [[ -n "$TERMINAL_BIN" && -n "${DISPLAY:-${WAYLAND_DISPLAY:-}}" ]]; then
  USE_GUI_TAB=1
elif [[ "${AMASE_GUI_TAB:-}" == "1" ]]; then
  USE_GUI_TAB=1
else
  USE_GUI_TAB=0
fi
# Resolve candidate models via the provider-agnostic registry/routing policy
ROLE="${AMASE_ROLE:-builder}"
FLEET_MODELS=()
if [[ -n "$REQUESTED_MODEL" ]]; then
  FLEET_MODELS+=("$REQUESTED_MODEL")
fi
if [[ -f "$CONFIG_FILE" ]]; then
  RESOLVE_ERR="$(mktemp)"
  if ! RESOLVED_MODELS=$(python3 "$ORCHESTRATOR_DIR/scripts/model_registry.py" --config "$CONFIG_FILE" resolve --role "$ROLE" 2>"$RESOLVE_ERR"); then
    echo "[-] Model routing resolution failed for role '$ROLE':" >&2
    cat "$RESOLVE_ERR" >&2 || true
    rm -f "$RESOLVE_ERR"
    exit 1
  fi
  rm -f "$RESOLVE_ERR"
  while IFS= read -r resolved_model; do
    [[ -n "$resolved_model" ]] && FLEET_MODELS+=("$resolved_model")
  done <<< "$RESOLVED_MODELS"
elif [[ -z "$REQUESTED_MODEL" ]]; then
  echo "[-] No project config at $CONFIG_FILE and no explicit model argument provided." >&2
  exit 1
fi
if [[ "${#FLEET_MODELS[@]}" -eq 0 ]]; then
  echo "[-] No candidate models resolved for role '$ROLE'. Configure persona_routing/routing in $CONFIG_FILE." >&2
  exit 1
fi

# Add active local Ollama models to worker candidate fleet only if explicitly enabled
ALLOW_LOCAL_LLM="false"
if [ -f "$CONFIG_FILE" ]; then
  ALLOW_LOCAL_LLM=$(jq -r '.allow_local_llm // .local_models // false' "$CONFIG_FILE" 2>/dev/null || echo "false")
fi
if [[ "${AMASE_ALLOW_LOCAL_LLM:-0}" == "1" ]]; then
  ALLOW_LOCAL_LLM="true"
fi

if [[ "$ALLOW_LOCAL_LLM" == "true" ]] && curl -s -m 1 http://localhost:11434/api/tags >/dev/null 2>&1; then
  LOCAL_CODER=$(curl -s http://localhost:11434/api/tags 2>/dev/null | grep -o '"qwen2.5-coder:[^"]*"' | tr -d '"' | head -n 1 || true)
  if [[ -n "$LOCAL_CODER" ]]; then
    echo "[+] Local Ollama coder model detected ($LOCAL_CODER), appended as opt-in fallback"
    FLEET_MODELS+=("ollama/$LOCAL_CODER")
  fi
fi

# Deduplicate
UNIQUE_FLEET=()
for m in "${FLEET_MODELS[@]}"; do
  [[ "$m" != opencode/* && "$m" != */* ]] && m="opencode/$m"
  [[ " ${UNIQUE_FLEET[*]} " =~ " ${m} " ]] || UNIQUE_FLEET+=("$m")
done

TASK_NAME=$(basename "$WORKTREE")
LOG_FILE="$WORKTREE/.amase-worker.log"
RUNNER_SCRIPT="$(cd "$WORKTREE" && pwd)/.amase-run.sh"
DONE_FILE="$WORKTREE/.amase-done"

# Automatic Worktree & Process Cleanup Trap on Interrupt
cleanup_on_interrupt() {
  echo ""
  echo "[!] Worker dispatch interrupted. Cleaning up worker processes and worktree..."
  pkill -P $$ 2>/dev/null || true
  pkill -f "$WORKTREE/.amase-run.sh" 2>/dev/null || true
  tmux kill-session -t "amase-$TASK_NAME" 2>/dev/null || true
  local parent_dir
  parent_dir="$(cd "$WORKTREE/../.." 2>/dev/null && pwd || true)"
  "$ORCHESTRATOR_DIR/scripts/abort-task.sh" --repo "${parent_dir:-$(pwd)}" --task "$TASK_NAME" 2>/dev/null || true
  exit 130
}
trap cleanup_on_interrupt INT TERM

# AMASE_PRECOMMIT_HOOK_START
install_precommit_hook() {
  local worktree="$1"
  local hook_dir hook_path
  hook_dir="$(git -C "$worktree" rev-parse --git-path hooks)"
  if [[ "$hook_dir" != /* ]]; then
    hook_dir="$worktree/$hook_dir"
  fi
  mkdir -p "$hook_dir"
  hook_path="$hook_dir/pre-commit"
  if [[ -f "$hook_path" ]] && ! grep -q "AMASE worker pre-commit guard" "$hook_path"; then
    cp "$hook_path" "$hook_path.amase-bak"
  fi
  cat > "$hook_path" <<'HOOK'
#!/usr/bin/env bash
# AMASE worker pre-commit guard: block Red Zone files and type bypasses.
set -euo pipefail

is_forbidden_file() {
  case "$1" in
    .env|.env.*|*/.env|*/.env.*) return 0 ;;
    .amase/scope.md) return 0 ;;
    package.json|Cargo.toml|pyproject.toml|requirements.txt|go.mod) return 0 ;;
  esac
  return 1
}

STAGED_FILES="$(git diff --cached --name-only 2>/dev/null || true)"
while IFS= read -r f; do
  [[ -n "$f" ]] || continue
  if is_forbidden_file "$f"; then
    echo "[-] BLOCKED: Forbidden file '$f' is staged for commit." >&2
    exit 1
  fi
done <<< "$STAGED_FILES"

TS_DIFF="$(git diff --cached --unified=0 -- '*.ts' '*.tsx' '*.mts' '*.cts' '*.js' '*.jsx' '*.mjs' '*.cjs' '*.svelte' '*.vue' 2>/dev/null || true)"
TYPE_BYPASS_RE='(^|[^A-Za-z0-9_$])as[[:space:]]+any([^A-Za-z0-9_$]|$)|@ts-ignore'
TYPE_BYPASS_FOUND=0
while IFS= read -r line; do
  [[ "$line" == +* && "$line" != +++* ]] || continue
  if [[ "$line" =~ $TYPE_BYPASS_RE ]]; then
    TYPE_BYPASS_FOUND=1
    break
  fi
done <<< "$TS_DIFF"
if [[ "$TYPE_BYPASS_FOUND" -eq 1 ]]; then
  echo "[-] BLOCKED: Forbidden type bypass ('as any' or '@ts-ignore') found in staged changes." >&2
  exit 1
fi
exit 0
HOOK
  chmod +x "$hook_path"
  echo "[+] Installed worker pre-commit hook at $hook_path"
}
# AMASE_PRECOMMIT_HOOK_END

# Safe Environment Inheritance from parent repo if not already present
PARENT_REPO="$(cd "$WORKTREE/../.." 2>/dev/null && pwd || true)"
if [[ -n "$PARENT_REPO" && -f "$PARENT_REPO/.env" && ! -f "$WORKTREE/.env" ]]; then
  cp -n "$PARENT_REPO/.env" "$WORKTREE/.env" 2>/dev/null || true
  if ! grep -qE "^\.env" "$WORKTREE/.gitignore" 2>/dev/null; then
    echo -e "\n.env\n.env.*\n" >> "$WORKTREE/.gitignore"
  fi
fi

install_precommit_hook "$WORKTREE"

rm -f "$LOG_FILE" "$DONE_FILE"

# Auto-tune OpenCode SQLite database for high concurrency: WAL mode, 10s busy timeout, synchronous NORMAL
python3 -c "
import sqlite3, os, time
p = os.path.expanduser('~/.local/share/opencode/opencode.db')
if os.path.exists(p):
    for attempt in range(5):
        try:
            conn = sqlite3.connect(p, timeout=5.0)
            conn.execute('PRAGMA journal_mode = WAL;')
            conn.execute('PRAGMA busy_timeout = 10000;')
            conn.execute('PRAGMA synchronous = NORMAL;')
            conn.close()
            break
        except sqlite3.OperationalError as e:
            if 'locked' in str(e).lower() or 'busy' in str(e).lower():
                time.sleep(0.2 * (2 ** attempt))
            else:
                break
        except Exception:
            break
" 2>/dev/null || true

INITIAL_COMMIT_TIME=$(git -C "$WORKTREE" log -1 --format="%ct" 2>/dev/null || echo 0)
INITIAL_COMMIT_HASH=$(git -C "$WORKTREE" rev-parse HEAD 2>/dev/null || true)
START_TIME=$(date +%s)

# Generate single-tab runner script that loops through models in ONE terminal tab
cat > "$RUNNER_SCRIPT" <<'EOF'
#!/usr/bin/env bash
set -uo pipefail

WORKTREE="$1"
OPENCODE_BIN="$2"
LOG_FILE="$3"
DONE_FILE="$4"
INIT_COMMIT="$5"
ORCHESTRATOR_DIR="$6"
shift 6
MODELS=("$@")
OPENCODE_TIMEOUT_SECONDS="${AMASE_OPENCODE_TIMEOUT_SECONDS:-600}"
STALL_REASON_FILE="$WORKTREE/.amase-model-stop-reason"

cd "$WORKTREE"
INIT_HEAD="$(git rev-parse HEAD 2>/dev/null || true)"
tty > "$WORKTREE/.amase-tty" 2>/dev/null || true

if [[ -f "$WORKTREE/.amase-tab-title" && -t 1 ]]; then
  printf '\033]0;%s\007' "$(cat "$WORKTREE/.amase-tab-title")"
fi
if [[ -f "$WORKTREE/.amase-task-header.txt" ]]; then
  echo "=========================================================="
  cat "$WORKTREE/.amase-task-header.txt"
  echo "=========================================================="
fi

PREV_FAIL_ERROR=""
MODEL_ATTEMPT=0

# Real provider quota errors only; a generic error event must NOT poison the quota cache
QUOTA_PATTERN='Free usage limit reached|rate_limit_exceeded|insufficient_quota|exceeded your current quota|quota exceeded|HTTP 429'

for MODEL in "${MODELS[@]}"; do

  # Re-anchor onto the current worktree inode each attempt. Settlement or
  # recovery may remove and recreate the worktree mid-fleet, which orphans
  # our cwd: every remaining attempt would then die instantly (uv_cwd
  # ENOENT) and the fleet would burn into a false FLEET_EXHAUSTED.
  if [[ ! -d "$WORKTREE" ]]; then
    echo "[!] Worktree no longer exists: $WORKTREE. Stopping fleet without failure marking."
    exit 0
  fi
  cd "$WORKTREE" || { echo "[!] Cannot re-enter worktree '$WORKTREE'. Stopping fleet without failure marking."; exit 0; }

  # Settlement/recreation may have wiped the task prompt file; restore it so
  # the next attempt is not dispatched with an empty prompt (observed live).
  PROMPT_BACKUP="$ORCHESTRATOR_DIR/.amase/task-prompts/$(basename "$WORKTREE").txt"
  if [[ ! -f "$WORKTREE/.amase-task-prompt.txt" && -f "$PROMPT_BACKUP" ]]; then
    cp "$PROMPT_BACKUP" "$WORKTREE/.amase-task-prompt.txt" 2>/dev/null || true
  fi

  # Check cross-worker persistent quota cooldown cache
  if [[ -f "$ORCHESTRATOR_DIR/scripts/quota_manager.py" ]]; then
    if ! python3 "$ORCHESTRATOR_DIR/scripts/quota_manager.py" --check "$MODEL" 2>/dev/null; then
      Q_MSG=$(python3 "$ORCHESTRATOR_DIR/scripts/quota_manager.py" --check "$MODEL" 2>&1 || true)
      echo "[-] Skipping $MODEL: $Q_MSG"
      continue
    fi
  fi

  echo "=========================================================="
  echo "[+] AMASE Worker starting model: $MODEL"
  echo "=========================================================="
  printf '{"task_id": "%s", "model": "%s", "start_time": %s}\n' "$(basename "$WORKTREE")" "$MODEL" "$(date +%s)" > "$WORKTREE/.amase-task-meta.json"

  PROMPT=$(cat "$WORKTREE/.amase-task-prompt.txt")
  if [[ -n "$PREV_FAIL_ERROR" ]]; then
    PROMPT=$(printf "%s\n\n## PRIORITY ADAPTIVE HANDOFF (PREVIOUS MODEL FAILED):\n%s\nDo NOT repeat the error above. Resolve this specific failure and ensure all tests pass.\n" "$PROMPT" "$PREV_FAIL_ERROR")
  fi
  
  # Stagger OpenCode startup across concurrent workers to serialize SQLite session table initialization
  if command -v flock >/dev/null 2>&1; then
    (
      flock -x -w 5 200 || true
      sleep 0.5
    ) 200>/tmp/amase-opencode-startup.lock
  else
    sleep $(( (RANDOM % 15) / 10 ))
  fi

  GLOBAL_OP_LOG="$HOME/.local/share/opencode/log/opencode.log"
  INIT_GLOBAL_OFFSET=0
  if [[ -f "$GLOBAL_OP_LOG" ]]; then
    INIT_GLOBAL_OFFSET=$(stat -c%s "$GLOBAL_OP_LOG" 2>/dev/null || echo 0)
  fi
  INIT_LOG_OFFSET=0
  if [[ -f "$LOG_FILE" ]]; then
    INIT_LOG_OFFSET=$(stat -c%s "$LOG_FILE" 2>/dev/null || echo 0)
  fi

  RUNNER_CONFIG="$WORKTREE/.amase/config.json"
  RUNNER_KIND="opencode"
  if [[ "$MODEL" == agy/* ]]; then
    RUNNER_KIND="agy"
  elif [[ -f "$ORCHESTRATOR_DIR/scripts/model_registry.py" ]]; then
    RUNNER_KIND=$(python3 "$ORCHESTRATOR_DIR/scripts/model_registry.py" --config "$RUNNER_CONFIG" runner --model "$MODEL" 2>/dev/null || echo "opencode")
  fi
  if [[ "$RUNNER_KIND" == "agy" ]]; then
    RUNNER_TIMEOUT_SECONDS=240
  else
    RUNNER_TIMEOUT_SECONDS="$OPENCODE_TIMEOUT_SECONDS"
  fi
  MODEL_ATTEMPT=$((MODEL_ATTEMPT + 1))
  ATTEMPT_LOG_DIR="$ORCHESTRATOR_DIR/.amase/model-attempts/$(basename "$WORKTREE")"
  mkdir -p "$ATTEMPT_LOG_DIR"
  MODEL_LOG="$ATTEMPT_LOG_DIR/attempt-$(date +%s%N)-$(printf '%02d' "$MODEL_ATTEMPT").log"
  MODEL_STARTED_EPOCH=$(date +%s)
  printf '[model-attempt start] model=%s runner=%s limit_seconds=%s started_at=%s log=%s\n' \
    "$MODEL" "$RUNNER_KIND" "$RUNNER_TIMEOUT_SECONDS" "$(date -Is)" "$MODEL_LOG" | tee -a "$LOG_FILE" "$MODEL_LOG"
  ATTEMPT_STOP_REASON=""
  AUTO_COMMIT_ERROR=""
  if [[ "$RUNNER_KIND" == "agy" ]]; then
    AGY_MODEL="${MODEL#agy/}"
    AGY_CMD="${AGY_BIN:-$HOME/.local/bin/agy}"
    AGY_ARGS=(-p "$PROMPT" --model "$AGY_MODEL" --mode auto --dangerously-skip-permissions --disable-slash-commands --output-format stream-json --add-dir "$WORKTREE")
    if command -v stdbuf >/dev/null 2>&1; then
      AGY_RUN=(timeout --kill-after=5s "${RUNNER_TIMEOUT_SECONDS}s" stdbuf -oL -eL "$AGY_CMD" "${AGY_ARGS[@]}")
    else
      AGY_RUN=(timeout --kill-after=5s "${RUNNER_TIMEOUT_SECONDS}s" "$AGY_CMD" "${AGY_ARGS[@]}")
    fi
    if [[ -f "$ORCHESTRATOR_DIR/scripts/stream_filter.py" ]]; then
      setsid "${AGY_RUN[@]}" > >(tee -a "$MODEL_LOG" | python3 -u "$ORCHESTRATOR_DIR/scripts/stream_filter.py" "$LOG_FILE") 2>&1 &
    else
      setsid "${AGY_RUN[@]}" > >(tee -a "$LOG_FILE" "$MODEL_LOG") 2>&1 &
    fi
  elif [[ "$RUNNER_KIND" == "opencode" ]]; then
    if command -v stdbuf >/dev/null 2>&1; then
      setsid timeout --kill-after=5s "${RUNNER_TIMEOUT_SECONDS}s" stdbuf -oL -eL "$OPENCODE_BIN" run --log-level warn --print-logs --model "$MODEL" --auto "$PROMPT" > >(tee -a "$LOG_FILE" "$MODEL_LOG") 2>&1 &
    else
      setsid timeout --kill-after=5s "${RUNNER_TIMEOUT_SECONDS}s" "$OPENCODE_BIN" run --log-level warn --print-logs --model "$MODEL" --auto "$PROMPT" > >(tee -a "$LOG_FILE" "$MODEL_LOG") 2>&1 &
    fi
  else
    echo "[-] Unsupported runner '$RUNNER_KIND' for model $MODEL; failing over..." | tee -a "$LOG_FILE"
    continue
  fi
  WORKER_PID=$!

  # Sub-watchdog: checks every 1s for real provider quota errors (ignoring file-read payloads)
  SUB_ELAPSED=0
  while kill -0 "$WORKER_PID" 2>/dev/null; do
    QUOTA_HIT=0
    if [[ -f "$LOG_FILE" ]] && [[ "$(stat -c%s "$LOG_FILE" 2>/dev/null || echo 0)" -gt "$INIT_LOG_OFFSET" ]] && tail -c +$((INIT_LOG_OFFSET + 1)) "$LOG_FILE" 2>/dev/null | grep -qE "$QUOTA_PATTERN"; then
      QUOTA_HIT=1
    elif [[ "$RUNNER_KIND" != agy && -f "$GLOBAL_OP_LOG" ]]; then
      CURR_OFFSET=$(stat -c%s "$GLOBAL_OP_LOG" 2>/dev/null || echo 0)
      if [[ "$CURR_OFFSET" -gt "$INIT_GLOBAL_OFFSET" ]]; then
        if tail -c +$((INIT_GLOBAL_OFFSET + 1)) "$GLOBAL_OP_LOG" 2>/dev/null | grep -qE "$QUOTA_PATTERN"; then
          QUOTA_HIT=1
        fi
      fi
    fi

    if [[ "$QUOTA_HIT" -eq 1 ]]; then
      ATTEMPT_STOP_REASON="provider_quota"
      echo ""
      echo "[!] Provider usage limit reached in provider log for $MODEL. Failing over..."
      if [[ -f "$ORCHESTRATOR_DIR/scripts/quota_manager.py" ]]; then
        python3 "$ORCHESTRATOR_DIR/scripts/quota_manager.py" --record "$MODEL" --reason "rate_limit_exceeded" 2>/dev/null || true
      fi
      kill -9 -- "-$WORKER_PID" 2>/dev/null || kill -9 "$WORKER_PID" 2>/dev/null || true
      break
    fi

    # SQLite busy or locked detection: back off and retry
    SQLITE_BUSY=0
    if [[ -f "$LOG_FILE" ]] && [[ "$(stat -c%s "$LOG_FILE" 2>/dev/null || echo 0)" -gt "$INIT_LOG_OFFSET" ]] && tail -c +$((INIT_LOG_OFFSET + 1)) "$LOG_FILE" 2>/dev/null | grep -q "database is locked"; then
      SQLITE_BUSY=1
    elif [[ -f "$GLOBAL_OP_LOG" ]]; then
      CURR_OFFSET=$(stat -c%s "$GLOBAL_OP_LOG" 2>/dev/null || echo 0)
      if [[ "$CURR_OFFSET" -gt "$INIT_GLOBAL_OFFSET" ]]; then
        if tail -c +$((INIT_GLOBAL_OFFSET + 1)) "$GLOBAL_OP_LOG" 2>/dev/null | grep -q "database is locked"; then
          SQLITE_BUSY=1
        fi
      fi
    fi

    if [[ "$SQLITE_BUSY" -eq 1 ]]; then
      ATTEMPT_STOP_REASON="sqlite_busy"
      echo ""
      echo "[!] SQLite busy detected in provider log. Retrying with backoff..."
      kill -9 -- "-$WORKER_PID" 2>/dev/null || kill -9 "$WORKER_PID" 2>/dev/null || true
      sleep 1
      break
    fi
    sleep 1
    SUB_ELAPSED=$((SUB_ELAPSED + 1))
  done
  WORKER_EXIT_STATUS=0
  wait "$WORKER_PID" 2>/dev/null || WORKER_EXIT_STATUS=$?
  MODEL_FINISHED_EPOCH=$(date +%s)
  MODEL_ELAPSED=$((MODEL_FINISHED_EPOCH - MODEL_STARTED_EPOCH))
  if [[ -f "$STALL_REASON_FILE" ]]; then
    read -r STOP_MODEL STOP_REASON < "$STALL_REASON_FILE" || true
    if [[ "${STOP_MODEL:-}" == "$MODEL" ]]; then
      ATTEMPT_STOP_REASON="${STOP_REASON:-output_stall}"
      rm -f "$STALL_REASON_FILE"
    fi
  fi
  if [[ -n "$ATTEMPT_STOP_REASON" ]]; then
    MODEL_OUTCOME="$ATTEMPT_STOP_REASON"
  elif [[ "$WORKER_EXIT_STATUS" -eq 124 ]] || {
    [[ "$WORKER_EXIT_STATUS" -eq 137 ]] && [[ "$MODEL_ELAPSED" -ge "$RUNNER_TIMEOUT_SECONDS" ]]
  }; then
    MODEL_OUTCOME="timeout"
  elif [[ "$WORKER_EXIT_STATUS" -eq 0 ]]; then
    MODEL_OUTCOME="runner_exit_zero"
  else
    MODEL_OUTCOME="runner_exit_$WORKER_EXIT_STATUS"
  fi
  printf '[model-attempt end] model=%s outcome=%s exit_status=%s elapsed_seconds=%s ended_at=%s\n' \
    "$MODEL" "$MODEL_OUTCOME" "$WORKER_EXIT_STATUS" "$MODEL_ELAPSED" "$(date -Is)" | tee -a "$LOG_FILE" "$MODEL_LOG"

  # Worktree removed (settled or recovered) while this model was running:
  # continuing would burn the rest of the fleet on a dead worktree and end in
  # a false FLEET_EXHAUSTED for an already-settled task. Stop quietly instead.
  if [[ ! -d "$WORKTREE" ]]; then
    echo "[!] Worktree removed during attempt: $WORKTREE. Stopping fleet without failure marking."
    exit 0
  fi

  # If git commit made, we are done. Compare HEAD hashes first so commits made
  # within the same second as the initial commit are still detected. Use
  # cwd-independent git -C so a stale (deleted/recreated worktree) cwd cannot
  # hide a commit that was already settled.
  LAST_COMMIT=$(git -C "$WORKTREE" log -1 --format="%ct" 2>/dev/null || echo 0)
  CURRENT_HEAD="$(git -C "$WORKTREE" rev-parse HEAD 2>/dev/null || true)"

  if { [[ -n "$CURRENT_HEAD" && "$CURRENT_HEAD" != "$INIT_HEAD" ]]; } || [ "$LAST_COMMIT" -gt "$INIT_COMMIT" ]; then
    echo ""
    echo "=========================================================="
    echo " [✓] TASK COMPLETED BY $MODEL"
    echo " [✓] Commit: $(git -C "$WORKTREE" log -1 --oneline)"
    echo " [✓] Files changed:"
    git -C "$WORKTREE" diff-tree --no-commit-id --name-status -r HEAD | sed 's/^/      /'
    echo "=========================================================="
    touch "$DONE_FILE"
    echo "[+] Auto-closing worker tab in 3s..."
    for i in 3 2 1; do
      echo "  $i..."
      sleep 1
    done
    exit 0
  fi

  # If worker made uncommitted changes in worktree that pass test-gate cleanly, verify they are REAL functional code changes
  REAL_CHANGES=$(git -C "$WORKTREE" status --porcelain 2>/dev/null | grep -vE '^\?\?\s+\.amase|^\s*M\s+\.amase|\.amase_|telemetry\.jsonl' || true)
  if [[ -n "$REAL_CHANGES" ]]; then
    GATE_SCRIPT="$WORKTREE/.amase/test-gate.sh"
    if [[ -x "$GATE_SCRIPT" ]] && "$GATE_SCRIPT" >/dev/null 2>&1; then
      echo ""
      echo "=========================================================="
      echo " [+] Worker changes passed test gate cleanly!"
      echo " [+] Auto-committing on behalf of $MODEL..."
      # Auto-commit needs a live cwd: re-anchor in case the worktree was
      # recreated (new inode) during the attempt.
      cd "$WORKTREE" 2>/dev/null || { echo "[!] Worktree removed before auto-commit: $WORKTREE. Stopping fleet without failure marking."; exit 0; }
      COMMIT_OUT=""
      if COMMIT_OUT=$(git add -A -- . ':!.amase-*' ':!.amase_*' ':!.amase/telemetry.jsonl' 2>&1 && git commit -m "feat($(basename "$WORKTREE")): completed by $MODEL" 2>&1); then
        echo " [✓] Commit: $(git log -1 --oneline)"
        echo " [✓] Files changed:"
        git diff-tree --no-commit-id --name-status -r HEAD | sed 's/^/      /'
        echo "=========================================================="
        touch "$DONE_FILE"
        echo "[+] Auto-closing worker tab in 3s..."
        for i in 3 2 1; do
          echo "  $i..."
          sleep 1
        done
        exit 0
      else
        AUTO_COMMIT_ERROR="Auto-commit failed after test gate passed (pre-commit guard or git error): ${COMMIT_OUT:-unknown git error}"
        printf '%s\n' "$AUTO_COMMIT_ERROR" | tee -a "$LOG_FILE" "$MODEL_LOG"
      fi
    fi
  fi

  echo "[-] Model $MODEL ended without a commit (outcome=$MODEL_OUTCOME, exit=$WORKER_EXIT_STATUS, elapsed=${MODEL_ELAPSED}s). Failing over..."

  # Only run the test gate for runner failures; timeout/watchdog stops are not test failures.
  PREV_FAIL_ERROR=""
  if [[ -n "$AUTO_COMMIT_ERROR" ]]; then
    PREV_FAIL_ERROR="$AUTO_COMMIT_ERROR. Full attempt log: $MODEL_LOG. Revert or unstage rejected files, then commit completed changes."
  elif [[ "$MODEL_OUTCOME" == "timeout" ]]; then
    PREV_FAIL_ERROR="Model $MODEL timed out after ${MODEL_ELAPSED}s (limit=${RUNNER_TIMEOUT_SECONDS}s, exit=$WORKER_EXIT_STATUS). This is not a test-gate failure. Full attempt log: $MODEL_LOG. Continue from the existing worktree and commit completed changes."
  elif [[ "$MODEL_OUTCOME" == "output_stall" || "$MODEL_OUTCOME" == "provider_quota" || "$MODEL_OUTCOME" == "sqlite_busy" ]]; then
    PREV_FAIL_ERROR="Model $MODEL was stopped by watchdog reason=$MODEL_OUTCOME after ${MODEL_ELAPSED}s (exit=$WORKER_EXIT_STATUS). This is not a test-gate failure. Full attempt log: $MODEL_LOG. Continue from the existing worktree."
  else
    GATE_SCRIPT="$WORKTREE/.amase/test-gate.sh"
    if [[ -x "$GATE_SCRIPT" ]]; then
      GATE_LOG="${MODEL_LOG%.log}.gate.log"
      if "$GATE_SCRIPT" > "$GATE_LOG" 2>&1; then
        GATE_STATUS=0
      else
        GATE_STATUS=$?
      fi
      cat "$GATE_LOG" >> "$MODEL_LOG"
      cat "$GATE_LOG" >> "$LOG_FILE"
      if [[ "$GATE_STATUS" -ne 0 ]]; then
        DIAG_ERR=$(grep -iE "error|fail|cannot find|not assignable|does not exist|\.ts:[0-9]+|\.js:[0-9]+" -B 1 -A 2 "$GATE_LOG" | tail -n 18 || true)
        if [[ -n "$DIAG_ERR" ]]; then
          PREV_FAIL_ERROR="Test gate failed (exit $GATE_STATUS). Full output: $GATE_LOG\n$DIAG_ERR"
        else
          PREV_FAIL_ERROR="Test gate failed (exit $GATE_STATUS). Full output: $GATE_LOG"
        fi
      else
        PREV_FAIL_ERROR="Model $MODEL exited without committing (exit=$WORKER_EXIT_STATUS); the test gate passed. Full attempt log: $MODEL_LOG. Continue from the current worktree and commit completed changes."
      fi
    else
      PREV_FAIL_ERROR="Model $MODEL ended without committing (outcome=$MODEL_OUTCOME, exit=$WORKER_EXIT_STATUS). Full attempt log: $MODEL_LOG. Continue from the current worktree."
    fi
  fi

  # Scope quota recording to bytes appended during THIS model's attempt:
  # a stale quota line from an earlier model must not poison this model's cooldown.
  if [[ -f "$LOG_FILE" ]] && [[ "$(stat -c%s "$LOG_FILE" 2>/dev/null || echo 0)" -gt "$INIT_LOG_OFFSET" ]] && tail -c +$((INIT_LOG_OFFSET + 1)) "$LOG_FILE" 2>/dev/null | grep -qiE "$QUOTA_PATTERN"; then
    if [[ -f "$ORCHESTRATOR_DIR/scripts/quota_manager.py" ]]; then
      python3 "$ORCHESTRATOR_DIR/scripts/quota_manager.py" --record "$MODEL" --reason "rate_limit_exceeded" 2>/dev/null || true
    fi
  fi
  python3 "$ORCHESTRATOR_DIR/scripts/diagnose-failure.py" "$WORKTREE" "$(basename "$WORKTREE")" "$MODEL" "$LOG_FILE" "$SUB_ELAPSED" --skip-model-abort 2>/dev/null || true
done

echo "[-] All fleet models exhausted."
python3 "$ORCHESTRATOR_DIR/scripts/diagnose-failure.py" "$WORKTREE" "$(basename "$WORKTREE")" "fleet-exhausted" "$LOG_FILE" "" --skip-model-abort 2>/dev/null || true
python3 "$ORCHESTRATOR_DIR/scripts/engine_incident.py" --record --script "scripts/dispatch-worker.sh" --signature "FLEET_EXHAUSTED" --message "All worker fleet models failed without producing a valid git commit for $(basename "$WORKTREE")" --project "$WORKTREE" 2>/dev/null || true
touch "$WORKTREE/.amase-failed"
echo "[-] Auto-closing failed worker tab in 2s..."
for i in 2 1; do
  echo "  $i..."
  sleep 1
done
exit 0
EOF

# A syntax error in the generated runner would otherwise be swallowed by the
# fleet failover loop and reported only as FLEET_EXHAUSTED. Fail loudly here.
if ! bash -n "$RUNNER_SCRIPT"; then
  echo "[-] Generated worker runner failed bash -n syntax check: $RUNNER_SCRIPT" >&2
  exit 1
fi

chmod +x "$RUNNER_SCRIPT"
export AGY_BIN
echo "$TASK_PROMPT. CRITICAL: Work strictly inside current directory ($WORKTREE). NEVER edit or git commit in the parent repo ($ORCHESTRATOR_DIR). When finished, commit changes with git." > "$WORKTREE/.amase-task-prompt.txt"
# Keep a backup outside the worktree: settlement may remove and recreate the
# worktree mid-fleet, and the runner must be able to restore the prompt so
# later attempts are not dispatched with an empty task context.
PROMPT_BACKUP_DIR="$ORCHESTRATOR_DIR/.amase/task-prompts"
mkdir -p "$PROMPT_BACKUP_DIR" 2>/dev/null || true
cp "$WORKTREE/.amase-task-prompt.txt" "$PROMPT_BACKUP_DIR/$TASK_NAME.txt" 2>/dev/null || true

HEADER_FILE="$WORKTREE/.amase-task-header.txt"
TAB_TITLE_FILE="$WORKTREE/.amase-tab-title"
python3 - "$WORKTREE/.amase-task-prompt.txt" "$HEADER_FILE" "$TAB_TITLE_FILE" "$TASK_NAME" "$WORKTREE/BACKLOG.md" <<'PYEOF'
import os, re, sys

prompt_path, header_path, tab_path, task_name, backlog_path = sys.argv[1:6]
with open(prompt_path, "r", encoding="utf-8", errors="replace") as f:
    raw = f.read()

cleaned = re.split(r"\.\s*CRITICAL:", raw, maxsplit=1)[0].strip()

def _clean_field(val: str) -> str:
    val = val.replace("`", "")
    val = re.sub(r"\*\*(.*?)\*\*", r"\1", val)
    return " ".join(val.split())

title_m = re.search(r"(?im)^(?:\s*[-*]\s*)?(?:\*\*)?Title:(?:\*\*)?\s*(.+)$", cleaned)
goal_m = re.search(r"(?im)^(?:\s*[-*]\s*)?(?:\*\*)?Goal:(?:\*\*)?\s*(.+)$", cleaned)
files_m = re.search(r"(?im)^(?:\s*[-*]\s*)?(?:\*\*)?Files:(?:\*\*)?\s*(.+)$", cleaned)

backlog_goal = ""
backlog_files = ""
if os.path.isfile(backlog_path):
    with open(backlog_path, "r", encoding="utf-8", errors="replace") as bf:
        lines = bf.read().splitlines()
    in_task = False
    task_pat = re.compile(rf"^\s*-\s*\[[ xX]\]\s*(?:\*\*)?{re.escape(task_name)}\b", re.IGNORECASE)
    for line in lines:
        if task_pat.match(line):
            in_task = True
            continue
        if in_task:
            if re.match(r"^\s*-\s*\[[ xX]\]\s*", line) or re.match(r"^(?:#|---)", line):
                break
            gm = re.match(r"^\s*[-*]\s*(?:\*\*)?Goal:(?:\*\*)?\s*(.+)$", line, re.IGNORECASE)
            if gm and not backlog_goal:
                backlog_goal = _clean_field(gm.group(1))
            fm = re.match(r"^\s*[-*]\s*(?:\*\*)?Files:(?:\*\*)?\s*(.+)$", line, re.IGNORECASE)
            if fm and not backlog_files:
                backlog_files = _clean_field(fm.group(1))

title = _clean_field(title_m.group(1)) if title_m else ""
if not title:
    m = re.search(
        r"(?:implement\s+task\s+[A-Z0-9-]+:\s*|-\s*\[[ x]\]\s*)(.+?)(?:\.\s+Verify\b|\.\s+When\b|\n|$)",
        cleaned,
        re.IGNORECASE,
    )
    candidate = m.group(1) if m else (cleaned.splitlines()[0] if cleaned else task_name)
    candidate = _clean_field(candidate)
    dup = re.match(r"^([A-Z]+-\d+):\s*(.+)$", candidate)
    if dup and dup.group(1).upper() == task_name.upper():
        candidate = dup.group(2).strip()
    title = candidate or task_name

goal = _clean_field(goal_m.group(1)) if goal_m else backlog_goal
files = _clean_field(files_m.group(1)) if files_m else backlog_files
if not files:
    found_paths = []
    for tok in re.findall(r"(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+", cleaned):
        if tok not in found_paths and not tok.startswith("http"):
            found_paths.append(tok)
    if found_paths:
        files = ", ".join(found_paths)

short_desc = title
dup = re.match(r"^([A-Z]+-\d+):\s*(.+)$", short_desc)
if dup and dup.group(1).upper() == task_name.upper():
    short_desc = dup.group(2).strip()
if len(short_desc) > 42:
    short_desc = short_desc[:39].rstrip() + "..."
tab_title = f"AMASE: {task_name} - {short_desc}" if short_desc and short_desc != task_name else f"AMASE: {task_name}"

header_lines = [f"Title: {title}"]
if goal and goal.lower() != title.lower():
    header_lines.append(f"Goal:  {goal}")
if files:
    header_lines.append(f"Files: {files}")

with open(header_path, "w", encoding="utf-8") as f:
    f.write("\n".join(header_lines) + "\n")

with open(tab_path, "w", encoding="utf-8") as f:
    f.write(tab_title)
PYEOF

TAB_TITLE="AMASE: $TASK_NAME"
if [[ -f "$TAB_TITLE_FILE" ]]; then
  TAB_TITLE=$(cat "$TAB_TITLE_FILE")
fi

echo "========================================================"
echo "[+] AMASE Worker Dispatch (Single Tab Mode)"
echo "[+] Worktree: $WORKTREE"
echo "[+] Models:   ${UNIQUE_FLEET[*]}"
echo "[+] Timestamp: $(date -Iseconds)"
echo "========================================================"

launch_worker_ui() {
  local term_name
  term_name=$(basename "$TERMINAL_BIN")
  case "$term_name" in
    ptyxis)
      # Try tab in active window; if no active window, open in new window
      if ! "$TERMINAL_BIN" --tab --working-directory="$WORKTREE" --title="$TAB_TITLE" -- "$RUNNER_SCRIPT" "$@" 2>/dev/null; then
        "$TERMINAL_BIN" --new-window --working-directory="$WORKTREE" --title="$TAB_TITLE" -- "$RUNNER_SCRIPT" "$@" &
      fi
      ;;
    gnome-terminal)
      "$TERMINAL_BIN" --tab --working-directory="$WORKTREE" --title="$TAB_TITLE" -- "$RUNNER_SCRIPT" "$@" 2>/dev/null || \
      "$TERMINAL_BIN" --window --working-directory="$WORKTREE" --title="$TAB_TITLE" -- "$RUNNER_SCRIPT" "$@" &
      ;;
    kitty)
      "$TERMINAL_BIN" --directory="$WORKTREE" --title="$TAB_TITLE" "$RUNNER_SCRIPT" "$@" &
      ;;
    alacritty)
      "$TERMINAL_BIN" --working-directory="$WORKTREE" --title="$TAB_TITLE" -e "$RUNNER_SCRIPT" "$@" &
      ;;
    wezterm)
      "$TERMINAL_BIN" start --cwd "$WORKTREE" -- "$RUNNER_SCRIPT" "$@" &
      ;;
    konsole)
      "$TERMINAL_BIN" --workdir="$WORKTREE" -p "tabtitle=$TAB_TITLE" -e "$RUNNER_SCRIPT" "$@" &
      ;;
    x-terminal-emulator|xterm)
      "$TERMINAL_BIN" -T "$TAB_TITLE" -e "$RUNNER_SCRIPT" "$@" &
      ;;
    *)
      "$RUNNER_SCRIPT" "$@" > "$LOG_FILE" 2>&1 &
      ;;
  esac
}

# Launch worker in GUI tab when USE_GUI_TAB=1 (default when builder_visible_tab=true and display available); otherwise detached tmux or headless background
: "${USE_GUI_TAB:=0}"
if [[ "${AMASE_GUI_TAB:-}" == "0" ]]; then
  USE_GUI_TAB=0
fi
if [[ "$USE_GUI_TAB" == "1" && -n "$TERMINAL_BIN" && -n "${DISPLAY:-${WAYLAND_DISPLAY:-}}" ]]; then
  echo "[+] Opening visible worker tab/window in $(basename "$TERMINAL_BIN")..."
  launch_worker_ui "$WORKTREE" "$OPENCODE_BIN" "$LOG_FILE" "$DONE_FILE" "$INITIAL_COMMIT_TIME" "$ORCHESTRATOR_DIR" "${UNIQUE_FLEET[@]}"
elif [[ "${AMASE_GUI_TAB:-}" != "0" && "$BUILDER_VISIBLE_TAB" != "false" ]] && command -v tmux >/dev/null 2>&1; then
  TMUX_SESSION="amase-$TASK_NAME"
  tmux kill-session -t "$TMUX_SESSION" 2>/dev/null || true
  echo "[+] Running worker in detached tmux session: $TMUX_SESSION (attach: tmux attach -t $TMUX_SESSION)"
  tmux new-session -d -s "$TMUX_SESSION" -c "$WORKTREE" "$RUNNER_SCRIPT" "$WORKTREE" "$OPENCODE_BIN" "$LOG_FILE" "$DONE_FILE" "$INITIAL_COMMIT_TIME" "$ORCHESTRATOR_DIR" "${UNIQUE_FLEET[@]}"
else
  echo "[+] Running worker in clean headless background (zero tab popups)..."
  "$RUNNER_SCRIPT" "$WORKTREE" "$OPENCODE_BIN" "$LOG_FILE" "$DONE_FILE" "$INITIAL_COMMIT_TIME" "$ORCHESTRATOR_DIR" "${UNIQUE_FLEET[@]}" > "$LOG_FILE" 2>&1 &
fi

# Watchdog in coordinator session
MAX_SECONDS=800
ELAPSED=0
persist_worker_failure() {
  local default_reason="$1"
  local parent_repo
  parent_repo="$(cd "$WORKTREE/../.." 2>/dev/null && pwd || true)"
  [[ -n "$parent_repo" ]] || return 0
  local fail_dir="$parent_repo/.amase/failures"
  local reason_file="$fail_dir/$TASK_NAME.reason"
  local log_out="$fail_dir/$TASK_NAME.log"
  local count_file="$fail_dir/$TASK_NAME.count"
  mkdir -p "$fail_dir"

  if [[ -f "$LOG_FILE" ]]; then
    tail -n 30 "$LOG_FILE" > "$log_out" 2>/dev/null || true
  fi

  local prev_cnt=0
  if [[ -f "$count_file" ]]; then
    prev_cnt=$(cat "$count_file" 2>/dev/null || echo 0)
    [[ "$prev_cnt" =~ ^[0-9]+$ ]] || prev_cnt=0
  fi
  echo $((prev_cnt + 1)) > "$count_file"

  if [[ -f "$ORCHESTRATOR_DIR/scripts/diagnose-failure.py" && -f "$LOG_FILE" ]]; then
    python3 - "$ORCHESTRATOR_DIR/scripts" "$LOG_FILE" "$WORKTREE" "$reason_file" "$default_reason" <<'PYEOF' 2>/dev/null || printf "%s\n" "$default_reason" > "$reason_file"
import importlib.util, os, sys
scripts_dir, log_file, worktree, reason_file, default_reason = sys.argv[1:6]
spec = importlib.util.spec_from_file_location("diagnose_failure", os.path.join(scripts_dir, "diagnose-failure.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
sig, reason, _ = mod.diagnose_log(log_file, repo_dir=worktree)
text = f"{sig}: {reason}" if reason else (sig or default_reason)
with open(reason_file, "w", encoding="utf-8") as f:
    f.write(text.strip() + "\n")
PYEOF
  else
    printf "%s\n" "$default_reason" > "$reason_file"
  fi
}

LAST_LOG_SIZE=0
STALL_SECONDS=0
STALL_REASON_FILE="$WORKTREE/.amase-model-stop-reason"
CURRENT_META_MODEL=""

while [ $ELAPSED -lt $MAX_SECONDS ]; do
  sleep 5
  ELAPSED=$((ELAPSED + 5))
  STALL_SECONDS=$((STALL_SECONDS + 5))

  # 0. Settlement or recovery may remove the worktree while the worker runs.
  # Nothing is watchable then; exit gracefully instead of persisting a false
  # SOCKET_STALL/FLEET_EXHAUSTED failure for an already-settled task.
  if [[ ! -d "$WORKTREE" ]]; then
    echo "[+] Worktree removed (task likely settled or recovered): $WORKTREE. Stopping watchdog."
    exit 0
  fi

  # 1. Check if git commit detected (hash catches same-second commits)
  LAST_COMMIT_TIME=$(git -C "$WORKTREE" log -1 --format="%ct" 2>/dev/null || echo 0)
  CURRENT_COMMIT_HASH=$(git -C "$WORKTREE" rev-parse HEAD 2>/dev/null || true)
  if { [[ -n "$CURRENT_COMMIT_HASH" && "$CURRENT_COMMIT_HASH" != "$INITIAL_COMMIT_HASH" ]]; } || [ "$LAST_COMMIT_TIME" -gt "$INITIAL_COMMIT_TIME" ]; then
    CURRENT_TIME=$(date +%s)
    echo "[+] Detected fresh commit in worktree ($((CURRENT_TIME - LAST_COMMIT_TIME))s ago). Worker task completed!"
    # Wait up to 5s for runner to cleanly exit and close the tab
    for _ in {1..5}; do
      if [[ -f "$DONE_FILE" ]] || ! pgrep -f "$WORKTREE/.amase-run.sh" >/dev/null 2>&1; then
        break
      fi
      sleep 1
    done
    exit 0
  fi

  # 2. Check done flag
  if [[ -f "$DONE_FILE" ]]; then
    echo "[+] Worker reported completion. Settling..."
    sleep 1
    exit 0
  fi

  if [[ -f "$WORKTREE/.amase-failed" ]]; then
    echo "[-] Worker reported all fleet models failed. Waiting for tab closure..."
    for _ in {1..3}; do
      if ! pgrep -f "$WORKTREE/.amase-run.sh" >/dev/null 2>&1; then
        break
      fi
      sleep 1
    done
    persist_worker_failure "FLEET_EXHAUSTED: All worker fleet models failed without producing a valid git commit"
    PARENT_REPO="$(cd "$WORKTREE/../.." 2>/dev/null && pwd || true)"
    "$ORCHESTRATOR_DIR/scripts/abort-task.sh" --repo "${PARENT_REPO:-$(pwd)}" --task "$TASK_NAME" 2>/dev/null || true
    exit 1
  fi

  # Track log activity for heartbeat across worker log and global opencode log
  ACTIVE_OUTPUT=0
  if [[ -f "$LOG_FILE" ]]; then
    CURRENT_LOG_SIZE=$(stat -c%s "$LOG_FILE" 2>/dev/null || echo 0)
    if [ "$CURRENT_LOG_SIZE" -gt "$LAST_LOG_SIZE" ]; then
      LAST_LOG_SIZE="$CURRENT_LOG_SIZE"
      ACTIVE_OUTPUT=1
    fi
  fi
  GLOBAL_LOG="$HOME/.local/share/opencode/log/opencode.log"
  if [[ -f "$GLOBAL_LOG" ]]; then
    CURRENT_GLOBAL_SIZE=$(stat -c%s "$GLOBAL_LOG" 2>/dev/null || echo 0)
    if [ "$CURRENT_GLOBAL_SIZE" -gt "${LAST_GLOBAL_SIZE:-0}" ]; then
      LAST_GLOBAL_SIZE="$CURRENT_GLOBAL_SIZE"
      ACTIVE_OUTPUT=1
    fi
  fi
  if [ "$ACTIVE_OUTPUT" -eq 1 ]; then
    STALL_SECONDS=0
  fi

  CURRENT_META_MODEL=""
  if [[ -f "$WORKTREE/.amase-task-meta.json" ]]; then
    CURRENT_META_MODEL=$(grep -o '"model": *"[^"]*"' "$WORKTREE/.amase-task-meta.json" 2>/dev/null | cut -d'"' -f4 || true)
  fi
  if [[ -n "$CURRENT_META_MODEL" && "$CURRENT_META_MODEL" != "${LAST_REPORTED_MODEL:-}" ]]; then
    echo "[+] Active worker model: $CURRENT_META_MODEL"
    LAST_REPORTED_MODEL="$CURRENT_META_MODEL"
  fi

  if [ "$STALL_SECONDS" -ge "$STALL_TIMEOUT_SECONDS" ]; then
    printf '%s output_stall\n' "$CURRENT_META_MODEL" > "$STALL_REASON_FILE"
    echo "[-] Watchdog stop: reason=output_stall model=${CURRENT_META_MODEL:-unknown} no_log_activity_seconds=$STALL_SECONDS threshold_seconds=$STALL_TIMEOUT_SECONDS at=$(date -Is)"
    RUNNER_PID=$(pgrep -f "$WORKTREE/.amase-run.sh" | head -n 1 || true)
    if [[ -n "$RUNNER_PID" ]]; then
      pkill -TERM -P "$RUNNER_PID" 2>/dev/null || true
      pkill -P "$RUNNER_PID" opencode 2>/dev/null || true
      pkill -P "$RUNNER_PID" agy 2>/dev/null || true
    fi
    STALL_SECONDS=0
  fi

  # Report model transitions and periodic heartbeat progress
  if [ $((ELAPSED % 15)) -eq 0 ]; then
    LAST_LINE="..."
    if [[ -f "$LOG_FILE" ]]; then
      if [[ -f "$ORCHESTRATOR_DIR/scripts/stream_filter.py" ]]; then
        LAST_LINE=$(python3 "$ORCHESTRATOR_DIR/scripts/stream_filter.py" --last-activity "$LOG_FILE" 2>/dev/null | head -c 80 || true)
      else
        LAST_LINE=$(grep -v "^$" "$LOG_FILE" 2>/dev/null | grep -v '^[[:space:]]*{' | tail -n 1 | head -c 80 || true)
      fi
      [[ -z "$LAST_LINE" ]] && LAST_LINE="..."
    fi
    echo "[Heartbeat] ${ELAPSED}s elapsed (${CURRENT_META_MODEL:-worker}) | Activity: $LAST_LINE"
  fi
done

echo "[-] Dispatcher timeout (${MAX_SECONDS}s reached). Cleaning up worktree..."
persist_worker_failure "SOCKET_STALL: Worker dispatcher timeout (${MAX_SECONDS}s reached)"
PARENT_REPO="$(cd "$WORKTREE/../.." 2>/dev/null && pwd || true)"
"$ORCHESTRATOR_DIR/scripts/abort-task.sh" --repo "${PARENT_REPO:-$(pwd)}" --task "$TASK_NAME" 2>/dev/null || true
exit 1
