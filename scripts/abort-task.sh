#!/usr/bin/env bash
# ==============================================================================
# AMASE Task Abort & Worktree Preserver
# Stops workers and archives the complete attempt worktree before retry or cancellation.
# Usage: scripts/abort-task.sh --repo <repo_path> --task <task_id>
# ==============================================================================
set -euo pipefail

TARGET_REPO=""
TASK_ID=""
CANCEL_TASK=false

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
    --cancel)
      CANCEL_TASK=true
      shift
      ;;
    *)
      if [[ -z "$TASK_ID" ]]; then
        TASK_ID="$1"
        shift
      else
        echo "Unknown argument: $1"
        exit 1
      fi
      ;;
  esac
done

if [[ -z "$TARGET_REPO" ]]; then
  TARGET_REPO="$(pwd)"
fi

if [[ -z "$TASK_ID" ]]; then
  echo "Usage: $0 --repo <repo_path> --task <task_id> [--cancel]"
  exit 1
fi

if ! TARGET_REPO="$(git -C "$TARGET_REPO" rev-parse --show-toplevel 2>/dev/null)"; then
  echo "[-] Error: $TARGET_REPO is not a git repository." >&2
  exit 1
fi

WORKTREE_PATH="$TARGET_REPO/.worktrees/$TASK_ID"
BRANCH_NAME="feature/$TASK_ID"
CANCEL_FILE="$TARGET_REPO/.amase/failures/$TASK_ID.cancelled"
TASK_LOCK_FILE="$TARGET_REPO/.amase/failures/$TASK_ID.lock"
RECOVERY_ROOT="$TARGET_REPO/.amase/recovered-worktrees"
RECOVERY_STAMP="$(date +%Y%m%dT%H%M%S)-$$"
RECOVERY_PATH="$RECOVERY_ROOT/$TASK_ID-$RECOVERY_STAMP"
RECOVERY_BRANCH="recovered/$TASK_ID/$RECOVERY_STAMP"

echo "[+] Aborting task: $TASK_ID in $TARGET_REPO..."

if [[ "$CANCEL_TASK" == "true" ]]; then
  mkdir -p "$(dirname "$CANCEL_FILE")"
  exec 9>"$TASK_LOCK_FILE"
  flock -x 9
  touch "$CANCEL_FILE"
  flock -u 9
fi

# 1. Close worker terminal tab if registered
if [[ -f "$WORKTREE_PATH/.amase-tty" ]]; then
  WORKER_TTY=$(cat "$WORKTREE_PATH/.amase-tty" 2>/dev/null | sed 's|/dev/||' || true)
  if [[ -n "$WORKER_TTY" && "$WORKER_TTY" != "not a tty" ]]; then
    pkill -HUP -t "$WORKER_TTY" 2>/dev/null || true
  fi
fi

# 2. Terminate any running worker processes for this worktree gracefully, then force
pkill -TERM -f "$WORKTREE_PATH" 2>/dev/null || true
sleep 0.5
pkill -9 -f "$WORKTREE_PATH" 2>/dev/null || true

# 2. Archive the entire attempt before freeing the task worktree path.
if [[ -d "$WORKTREE_PATH" ]]; then
  mkdir -p "$RECOVERY_ROOT"
  if git -C "$TARGET_REPO" worktree list --porcelain | grep -Fxq "worktree $WORKTREE_PATH"; then
    if ! git -C "$TARGET_REPO" worktree move "$WORKTREE_PATH" "$RECOVERY_PATH"; then
      echo "[-] Could not archive $WORKTREE_PATH; leaving it untouched." >&2
      exit 1
    fi
    CURRENT_BRANCH="$(git -C "$RECOVERY_PATH" branch --show-current)"
    if [[ "$CURRENT_BRANCH" == "$BRANCH_NAME" ]]; then
      if ! git -C "$RECOVERY_PATH" branch -m "$RECOVERY_BRANCH"; then
        echo "[-] Archived worktree at $RECOVERY_PATH, but could not rename its branch." >&2
        exit 1
      fi
    fi
  else
    if ! mv "$WORKTREE_PATH" "$RECOVERY_PATH"; then
      echo "[-] Could not preserve $WORKTREE_PATH; leaving it untouched." >&2
      exit 1
    fi
  fi
  echo "[+] Preserved aborted attempt at $RECOVERY_PATH"
fi

# Do not delete a task branch if it exists without its worktree.
if git -C "$TARGET_REPO" show-ref --verify --quiet "refs/heads/$BRANCH_NAME"; then
  echo "[!] Preserved branch $BRANCH_NAME for manual recovery."
fi

echo "[+] Task $TASK_ID stopped; any existing worktree was preserved."
exit 0
