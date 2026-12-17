#!/usr/bin/env bash
set -euo pipefail

ORCHESTRATOR_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

usage() {
  echo "Usage: $0 --repo <path-to-repo> --task <task-id> [--test-cmd <cmd>] [--failure-output <text|file>] [--retry-count <n>] [--split-threshold <n>]"
  echo "Example: $0 --repo /path/to/repo --task fill-button-action --test-cmd 'bunx vitest run'"
  exit 1
}

TARGET_REPO=""
TASK_ID=""
TEST_CMD=""
FAILURE_OUTPUT_ARG=""
RETRY_COUNT_ARG=""
SPLIT_THRESHOLD="${AMASE_SPLIT_THRESHOLD:-2}"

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
    --test-cmd)
      TEST_CMD="$2"
      shift 2
      ;;
    --failure-output)
      FAILURE_OUTPUT_ARG="$2"
      shift 2
      ;;
    --retry-count)
      RETRY_COUNT_ARG="$2"
      shift 2
      ;;
    --split-threshold)
      SPLIT_THRESHOLD="$2"
      shift 2
      ;;
    *)
      usage
      ;;
  esac
done

if [[ -z "$TARGET_REPO" || -z "$TASK_ID" ]]; then
  usage
fi

if [[ ! -d "$TARGET_REPO/.git" ]]; then
  echo "[-] Error: $TARGET_REPO is not a git repository."
  exit 1
fi

BRANCH_NAME="feature/$TASK_ID"
WORKTREE_PATH="$TARGET_REPO/.worktrees/$TASK_ID"

echo "========================================================"
echo " AMASE Autonomous Worktree Task Runner"
echo " Target Repo: $TARGET_REPO"
echo " Task ID:     $TASK_ID"
echo " Branch:      $BRANCH_NAME"
echo " Worktree:    $WORKTREE_PATH"
echo "========================================================"

# 0. Check writable filesystem in TARGET_REPO
if ! touch "$TARGET_REPO/.amase_write_test" 2>/dev/null; then
  echo "[-] ERROR: $TARGET_REPO is read-only in this session."
  echo "[-] Ensure AGY / CLI was started with write permissions on $TARGET_REPO (e.g. 'agy $TARGET_REPO')."
  exit 1
fi
rm -f "$TARGET_REPO/.amase_write_test"

# 1. Ensure .worktrees and AMASE runtime artifacts are ignored in the target repo
if ! grep -q "^\.worktrees" "$TARGET_REPO/.gitignore" 2>/dev/null; then
  echo -e "\n.worktrees/" >> "$TARGET_REPO/.gitignore"
  echo "[+] Added .worktrees/ to $TARGET_REPO/.gitignore"
fi
for pattern in ".amase-*" ".amase_*"; do
  if ! grep -qFx "$pattern" "$TARGET_REPO/.gitignore" 2>/dev/null; then
    [[ -s "$TARGET_REPO/.gitignore" && -n "$(tail -c1 "$TARGET_REPO/.gitignore" 2>/dev/null)" ]] && echo "" >> "$TARGET_REPO/.gitignore"
    echo "$pattern" >> "$TARGET_REPO/.gitignore"
    echo "[+] Added $pattern to $TARGET_REPO/.gitignore"
  fi
done

# 2. Capture previous failure output if stale worktree failed, then cleanup
FAILURE_DIR="$TARGET_REPO/.amase/failures"
FAILURE_REASON_FILE="$FAILURE_DIR/$TASK_ID.reason"
FAILURE_LOG_FILE="$FAILURE_DIR/$TASK_ID.log"
FAILURE_COUNT_FILE="$FAILURE_DIR/$TASK_ID.count"
CANCEL_FILE="$FAILURE_DIR/$TASK_ID.cancelled"
TASK_LOCK_FILE="$FAILURE_DIR/$TASK_ID.lock"

if [[ -f "$CANCEL_FILE" ]]; then
  echo "[!] Task $TASK_ID is cancelled; no retry or worktree will be created."
  exit 0
fi
mkdir -p "$FAILURE_DIR"

if [ -d "$WORKTREE_PATH" ]; then
  if [[ -f "$WORKTREE_PATH/.amase-failed" || -f "$WORKTREE_PATH/.amase-worker.log" ]]; then
    mkdir -p "$FAILURE_DIR"
    if [[ -f "$WORKTREE_PATH/.amase-worker.log" ]]; then
      tail -n 30 "$WORKTREE_PATH/.amase-worker.log" > "$FAILURE_LOG_FILE" 2>/dev/null || true
    fi
    if [[ -f "$WORKTREE_PATH/.amase-failed" ]]; then
      PREV_CNT=$(cat "$FAILURE_COUNT_FILE" 2>/dev/null || echo 0)
      [[ "$PREV_CNT" =~ ^[0-9]+$ ]] || PREV_CNT=0
      echo $((PREV_CNT + 1)) > "$FAILURE_COUNT_FILE"
    fi
  fi
  echo "[!] Worktree $WORKTREE_PATH already exists. Archiving before retry..."
  "$ORCHESTRATOR_DIR/scripts/abort-task.sh" --repo "$TARGET_REPO" --task "$TASK_ID" || {
    echo "[-] Could not preserve stale worktree $WORKTREE_PATH; refusing to discard it." >&2
    exit 1
  }
fi

# 2a. Resolve failure count and previous failure output; auto-split on repeated failure
FAILURE_INFO=$(python3 - "$TARGET_REPO" "$TASK_ID" "$FAILURE_LOG_FILE" "$FAILURE_COUNT_FILE" "$FAILURE_OUTPUT_ARG" "$RETRY_COUNT_ARG" "$FAILURE_REASON_FILE" <<'PYEOF'
import json, os, sys

repo_dir, task_id, log_file, count_file, arg_fail, arg_retry, reason_file = sys.argv[1:8]
repo_abs = os.path.abspath(repo_dir)

local_count = 0
if os.path.isfile(count_file):
    try:
        local_count = int(open(count_file, "r", encoding="utf-8").read().strip() or "0")
    except Exception:
        local_count = 0

arg_count = 0
if arg_retry.isdigit():
    arg_count = int(arg_retry)

retro_count = 0
retro_reason = ""
retro_path = os.path.expanduser("~/.amase/retrospectives.jsonl")
if os.path.isfile(retro_path):
    try:
        with open(retro_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except Exception:
                    continue
                if os.path.abspath(entry.get("project", "")) != repo_abs:
                    continue
                if entry.get("task_id") != task_id:
                    continue
                sig = entry.get("failure_signature", "")
                if sig == "SUCCESS":
                    retro_count = 0
                    retro_reason = ""
                else:
                    retro_count += 1
                    reason = entry.get("reason", "")
                    retro_reason = f"{sig}: {reason}".strip(": ")
    except Exception:
        pass

failure_count = max(local_count, arg_count, retro_count)

failure_text = ""
if arg_fail:
    if os.path.isfile(arg_fail):
        try:
            with open(arg_fail, "r", encoding="utf-8", errors="replace") as f:
                failure_text = "".join(f.readlines()[-30:]).strip()
        except Exception:
            failure_text = arg_fail
    else:
        failure_text = arg_fail.strip()
elif os.path.isfile(log_file):
    try:
        with open(log_file, "r", encoding="utf-8", errors="replace") as f:
            failure_text = "".join(f.readlines()[-30:]).strip()
    except Exception:
        pass

reason_summary = ""
if os.path.isfile(reason_file):
    try:
        with open(reason_file, "r", encoding="utf-8", errors="replace") as f:
            reason_summary = f.read().strip()
    except Exception:
        pass

if reason_summary and reason_summary not in failure_text:
    if failure_text:
        failure_text = f"Failure reason: {reason_summary}\n{failure_text}"
    else:
        failure_text = reason_summary

if not failure_text and retro_reason:
    failure_text = retro_reason

if len(failure_text) > 1500:
    failure_text = failure_text[-1500:]

print(failure_count)
print(failure_text)
PYEOF
)

FAILURE_COUNT=$(echo "$FAILURE_INFO" | head -n 1)
[[ "$FAILURE_COUNT" =~ ^[0-9]+$ ]] || FAILURE_COUNT=0
PREV_FAILURE_OUTPUT=$(echo "$FAILURE_INFO" | tail -n +2)

if [[ "$SPLIT_THRESHOLD" =~ ^[0-9]+$ ]] && [[ "$FAILURE_COUNT" -ge "$SPLIT_THRESHOLD" ]]; then
  exec 9>"$TASK_LOCK_FILE"
  flock -x 9
  if [[ -f "$CANCEL_FILE" ]]; then
    flock -u 9
    echo "[!] Task $TASK_ID is cancelled; skipping auto-split."
    exit 0
  fi
  echo "[!] Task $TASK_ID has failed $FAILURE_COUNT time(s) (threshold: $SPLIT_THRESHOLD). Auto-splitting via scripts/pm.py --split..."
  if [[ -f "$ORCHESTRATOR_DIR/scripts/pm.py" ]]; then
    python3 "$ORCHESTRATOR_DIR/scripts/pm.py" --split "$TASK_ID" --repo "$TARGET_REPO" || {
      echo "[!] Warning: scripts/pm.py --split exited non-zero; continuing task setup." >&2
    }
  fi
  flock -u 9
fi

# 2b. Auto-commit dirty governance state on main before worktree branching
DIRTY_GOV=$(git -C "$TARGET_REPO" status --porcelain BACKLOG.md .amase 2>/dev/null || true)
if [[ -n "$DIRTY_GOV" ]]; then
  echo "[+] Auto-committing uncommitted governance state on $(git -C "$TARGET_REPO" branch --show-current)..."
  git -C "$TARGET_REPO" add BACKLOG.md .amase/ 2>/dev/null || true
  git -C "$TARGET_REPO" commit -m "chore(amase): sync governance and backlog state" 2>/dev/null || true
fi

# 3. Create isolated ephemeral worktree
exec 9>"$TASK_LOCK_FILE"
flock -x 9
if [[ -f "$CANCEL_FILE" ]]; then
  flock -u 9
  echo "[!] Task $TASK_ID is cancelled; skipping worktree creation."
  exit 0
fi
echo "[+] Creating Git worktree on branch $BRANCH_NAME..."
if git -C "$TARGET_REPO" show-ref --verify --quiet "refs/heads/$BRANCH_NAME"; then
  RECOVERY_BRANCH="recovered/$TASK_ID/stale-$(date +%Y%m%dT%H%M%S)-$$"
  if ! git -C "$TARGET_REPO" branch -m "$BRANCH_NAME" "$RECOVERY_BRANCH"; then
    flock -u 9
    echo "[-] Existing branch $BRANCH_NAME could not be preserved; refusing to replace it." >&2
    exit 1
  fi
  echo "[+] Preserved existing branch as $RECOVERY_BRANCH"
fi
mkdir -p "$(dirname "$WORKTREE_PATH")"
git -C "$TARGET_REPO" worktree add -b "$BRANCH_NAME" "$WORKTREE_PATH"
flock -u 9

for pattern in ".amase-*" ".amase_*"; do
  if ! grep -qFx "$pattern" "$WORKTREE_PATH/.gitignore" 2>/dev/null; then
    [[ -s "$WORKTREE_PATH/.gitignore" && -n "$(tail -c1 "$WORKTREE_PATH/.gitignore" 2>/dev/null)" ]] && echo "" >> "$WORKTREE_PATH/.gitignore"
    echo "$pattern" >> "$WORKTREE_PATH/.gitignore"
  fi
done

# 3b. Safe Environment Inheritance (.env replication with strict .gitignore exclusion)
if [[ -f "$TARGET_REPO/.env" ]]; then
  echo "[+] Parent repository .env detected. Replicating safely to worktree..."
  cp -n "$TARGET_REPO/.env" "$WORKTREE_PATH/.env" 2>/dev/null || true
  if ! grep -qE "^\.env" "$WORKTREE_PATH/.gitignore" 2>/dev/null; then
    echo -e "\n.env\n.env.*\n" >> "$WORKTREE_PATH/.gitignore"
    echo "[+] Ensured .env is excluded in $WORKTREE_PATH/.gitignore"
  fi
fi

# 3c. Replicate gitignored framework build & typegen caches if present in parent repo
FRAMEWORK_CACHES=(".wxt" ".svelte-kit" ".nuxt" ".next/types" ".astro")
for F_CACHE in "${FRAMEWORK_CACHES[@]}"; do
  if [[ -d "$TARGET_REPO/$F_CACHE" && ! -e "$WORKTREE_PATH/$F_CACHE" ]]; then
    echo "[+] Parent framework cache ($F_CACHE) detected. Replicating to worktree..."
    mkdir -p "$(dirname "$WORKTREE_PATH/$F_CACHE")"
    cp -r "$TARGET_REPO/$F_CACHE" "$WORKTREE_PATH/$F_CACHE" 2>/dev/null || true
  fi
done

# Ensure Orca knows this repo and exposes its worktrees
ORCA_SHIM="${ORCA_SHIM:-$HOME/.config/orca/linux-orca-cli-shim/orca}"
if [[ -x "$ORCA_SHIM" ]] && "$ORCA_SHIM" status >/dev/null 2>&1; then
  "$ORCA_SHIM" repo add --path "$TARGET_REPO" >/dev/null 2>&1 || true
  "$ORCA_SHIM" repo set --repo "path:$TARGET_REPO" --external-worktree-visibility show >/dev/null 2>&1 || true
fi

# 4. Inject Scoped Agent Directives & Boundaries into Worktree root
if [[ -x "$ORCHESTRATOR_DIR/scripts/generate-agent.sh" ]]; then
  "$ORCHESTRATOR_DIR/scripts/generate-agent.sh" --repo "$TARGET_REPO" --role builder --task "$TASK_ID" > "$WORKTREE_PATH/.amase-rules.md"
  echo "[+] Generated role-bounded builder directives with scope enforcement in .amase-rules.md"
else
  cat "$ORCHESTRATOR_DIR/prompts/swarm_invariants.md" \
      "$ORCHESTRATOR_DIR/prompts/design.md" \
      "$ORCHESTRATOR_DIR/prompts/ponytail.md" \
      "$ORCHESTRATOR_DIR/prompts/caveman.md" > "$WORKTREE_PATH/.amase-rules.md"
fi

if [[ -n "$PREV_FAILURE_OUTPUT" ]]; then
  printf "%s\n" "$PREV_FAILURE_OUTPUT" > "$WORKTREE_PATH/.amase-retry-feedback.txt"
  {
    echo ""
    echo "## PREVIOUS ATTEMPT FAILURE FEEDBACK (RETRY):"
    echo "Resolve the following failure from the previous attempt and do not repeat it:"
    echo '```'
    printf "%s\n" "$PREV_FAILURE_OUTPUT"
    echo '```'
  } >> "$WORKTREE_PATH/.amase-rules.md"
  echo "[+] Injected previous failure feedback into .amase-rules.md and .amase-retry-feedback.txt"
fi

# Link or copy skills so child agents can access them directly
IS_UI_TASK=false
TASK_CONTEXT="$TASK_ID"
if [[ -f "$TARGET_REPO/BACKLOG.md" ]]; then
  BACKLOG_TASK_BLOCK=$(python3 - "$TARGET_REPO/BACKLOG.md" "$TASK_ID" << 'PYEOF'
import re, sys
backlog_path, task_id = sys.argv[1], sys.argv[2]
try:
    with open(backlog_path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
except Exception:
    sys.exit(0)
pat = re.compile(r"^\s*-\s+\[[ xX]\]\s+(?:\*\*)?" + re.escape(task_id) + r"(?:\b|:|\*\*)")
collecting = False
out = []
for line in lines:
    if pat.search(line):
        collecting = True
        out.append(line)
        continue
    if collecting:
        if re.match(r"^\s*-\s+\[[ xX]\]\s+", line) or re.match(r"^#{1,6}\s+", line):
            break
        out.append(line)
print("".join(out).strip())
PYEOF
)
  if [[ -n "$BACKLOG_TASK_BLOCK" ]]; then
    TASK_CONTEXT="$TASK_ID $BACKLOG_TASK_BLOCK"
  fi
fi

if echo "$TASK_CONTEXT" | grep -qiE '\b(ui|ux|styles?|css|scss|html|tsx|jsx|svelte|vue|components?|buttons?|forms?|inputs?|popup|modals?|navbar|sidebar|layout|themes?|colors?)\b'; then
  IS_UI_TASK=true
fi

INJECTED_SKILLS=0
SKIPPED_UI_SKILL=false
for skill_dir in "$ORCHESTRATOR_DIR/skills/"*; do
  [[ -d "$skill_dir" ]] || continue
  skill_name=$(basename "$skill_dir")
  if [[ "$skill_name" == "ui-ux-pro-max" && "$IS_UI_TASK" != "true" ]]; then
    SKIPPED_UI_SKILL=true
    continue
  fi
  if [[ -e "$WORKTREE_PATH/skills/$skill_name" || -e "$WORKTREE_PATH/.agents/skills/$skill_name" ]]; then
    continue
  fi
  mkdir -p "$WORKTREE_PATH/.agents/skills"
  cp -rn "$skill_dir" "$WORKTREE_PATH/.agents/skills/" 2>/dev/null || true
  INJECTED_SKILLS=$((INJECTED_SKILLS + 1))
done
if [[ "$INJECTED_SKILLS" -gt 0 ]]; then
  echo "[+] Injected $INJECTED_SKILLS skill(s) into worktree (ui-ux-pro-max=${IS_UI_TASK})."
elif [[ "$SKIPPED_UI_SKILL" == "true" ]]; then
  echo "[+] Skills already present in worktree (skipped ui-ux-pro-max for non-UI task)."
else
  echo "[+] Skills already present in worktree; skipped duplicate injection."
fi

# 5. Export LiteLLM Gateway Endpoint for worker agents
export OPENAI_BASE_URL="http://localhost:4000/v1"
if [[ -z "${OPENAI_API_KEY:-}" && -n "${LITELLM_MASTER_KEY:-}" ]]; then
  export OPENAI_API_KEY="$LITELLM_MASTER_KEY"
fi
export OPENAI_MODEL_NAME="coding-fleet"

echo "[+] Environment configured to route through LiteLLM Proxy (:4000 -> coding-fleet)."
echo "[+] Worktree is ready for autonomous execution at: $WORKTREE_PATH"

# 6. Inject executable pre-commit hook into worktree
HOOK_DIR=$(git -C "$WORKTREE_PATH" rev-parse --git-path hooks)
mkdir -p "$HOOK_DIR"
MAIN_HOOK="$HOOK_DIR/pre-commit"

if [[ -f "$MAIN_HOOK" ]]; then
  cp "$MAIN_HOOK" "$MAIN_HOOK.bak"
  echo "[+] Backed up existing pre-commit hook."
fi

# Detect manifest file dynamically for pre-commit protection
MANIFEST_FILE=""
if [[ -f "$WORKTREE_PATH/package.json" ]]; then
  MANIFEST_FILE="package.json"
elif [[ -f "$WORKTREE_PATH/Cargo.toml" ]]; then
  MANIFEST_FILE="Cargo.toml"
elif [[ -f "$WORKTREE_PATH/pyproject.toml" ]]; then
  MANIFEST_FILE="pyproject.toml"
elif [[ -f "$WORKTREE_PATH/requirements.txt" ]]; then
  MANIFEST_FILE="requirements.txt"
elif [[ -f "$WORKTREE_PATH/go.mod" ]]; then
  MANIFEST_FILE="go.mod"
fi

cat > "$MAIN_HOOK" << HOOK
#!/usr/bin/env bash
set -euo pipefail
FORBIDDEN_FILES="${MANIFEST_FILE:+$MANIFEST_FILE }.amase/scope.md"
FORBIDDEN_PATTERNS=("as any" "@ts-ignore")
STAGED_FILES=\$(git diff --cached --name-only 2>/dev/null || true)
if [[ -n "\$STAGED_FILES" ]]; then
  for f in \$FORBIDDEN_FILES; do
    if echo "\$STAGED_FILES" | grep -qx "\$f"; then
      echo "[-] BLOCKED: Forbidden file '\$f' is staged for commit." >&2
      exit 1
    fi
  done
  TS_DIFF=\$(git diff --cached -- '*.ts' '*.tsx' '*.js' '*.jsx' 2>/dev/null || true)
  if [[ -n "\$TS_DIFF" ]]; then
    for pattern in "\${FORBIDDEN_PATTERNS[@]}"; do
      if echo "\$TS_DIFF" | grep -qE "\$pattern"; then
        echo "[-] BLOCKED: Forbidden pattern '\$pattern' found in staged changes." >&2
        exit 1
      fi
    done
  fi
fi
HOOK
exit 0
HOOK

chmod +x "$MAIN_HOOK"
echo "[+] Injected executable pre-commit hook blocking forbidden files/patterns."

# Set chmod 444 on .amase/scope.md in the worktree
chmod 444 "$WORKTREE_PATH/.amase/scope.md" 2>/dev/null || true

# 7. If test gate exists or test command provided, validate baseline
if [[ -z "$TEST_CMD" && -f "$WORKTREE_PATH/.amase/test-gate.sh" ]]; then
  TEST_CMD="$WORKTREE_PATH/.amase/test-gate.sh"
fi

if [[ -n "$TEST_CMD" ]]; then
  echo "[+] Validating baseline tests in worktree using: $TEST_CMD"
  (cd "$WORKTREE_PATH" && eval "$TEST_CMD") || {
    echo "[!] Baseline tests currently failing or unconfigured. Ready for agent to fix/implement."
  }
fi
