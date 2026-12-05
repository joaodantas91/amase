#!/usr/bin/env python3
"""AMASE Backlog Archival Engine.

Archives completed tasks (- [x]) from BACKLOG.md to BACKLOG_ARCHIVE.md
while preserving active tasks (- [ ]) in BACKLOG.md, reducing context bloat.

Usage:
    python3 scripts/archive_backlog.py --help
    python3 scripts/archive_backlog.py [--repo <dir>] [--backlog <path>] [--archive <path>] [--keep-recent <n>] [--dry-run]
"""

import argparse
import heapq
import os
import re
import sys
from typing import List, Tuple, Dict, Any

DEFAULT_PRIORITY = 2
_PRIORITY_LINE_RE = re.compile(
    r'^\s*(?:[-*]\s*)?(?:\*\*)?Priority(?:\*\*)?\s*:\s*(?:\*\*)?\s*P([0-3])\b',
    re.IGNORECASE,
)
_PRIORITY_INLINE_RE = re.compile(r'\bP([0-3])\b', re.IGNORECASE)
_DEPENDS_LINE_RE = re.compile(
    r'^\s*(?:[-*]\s*)?(?:\*\*)?Depends(?:\*\*)?\s*:\s*(?:\*\*)?\s*(.+)$',
    re.IGNORECASE,
)
_EMPTY_DEP_TOKENS = {"", "-", "none", "n/a", "null"}


DEFAULT_ARCHIVE_HEADER = """# AMASE Backlog Archive

Archived completed tasks from BACKLOG.md.
Maintained autonomously to keep active task context dense and under token budgets.

---

## Archived Tasks
"""


def _parse_priority(task_block_lines: List[str]) -> int:
    """Extract P0-P3 priority (0=highest, 3=lowest) from a task block."""
    for line in task_block_lines[1:]:
        match = _PRIORITY_LINE_RE.match(line)
        if match:
            return int(match.group(1))
    if task_block_lines:
        match = _PRIORITY_INLINE_RE.search(task_block_lines[0])
        if match:
            return int(match.group(1))
    return DEFAULT_PRIORITY


def _parse_depends(task_block_lines: List[str]) -> List[str]:
    """Extract dependency task IDs from Depends: lines in a task block."""
    deps: List[str] = []
    seen = set()
    for line in task_block_lines[1:]:
        match = _DEPENDS_LINE_RE.match(line)
        if not match:
            continue
        raw_value = match.group(1).strip().rstrip("*")
        for token in re.split(r'[\s,]+', raw_value):
            cleaned = token.strip("`*[]().,;")
            if cleaned.lower() in _EMPTY_DEP_TOKENS:
                continue
            if cleaned not in seen:
                seen.add(cleaned)
                deps.append(cleaned)
    return deps


def parse_backlog_content(content: str) -> Tuple[str, List[Dict[str, Any]]]:
    """Parse backlog markdown content into header and structured task items.
    
    Returns:
        (header_text, list_of_tasks)
        where each task is a dict:
        {
            'task_id': str,
            'is_completed': bool,
            'priority': int,
            'depends': List[str],
            'raw_text': str,
        }
    """
    lines = content.splitlines()
    task_start_indices = []
    task_regex = re.compile(r'^- \[(x| )\] \*\*([A-Za-z0-9_-]+):?\s*(.*)$', re.IGNORECASE)

    for idx, line in enumerate(lines):
        match = task_regex.match(line.strip())
        if match:
            is_done = match.group(1).lower() == 'x'
            task_id = match.group(2).strip()
            task_start_indices.append((idx, task_id, is_done))

    if not task_start_indices:
        return content, []

    first_task_idx = task_start_indices[0][0]
    if first_task_idx > 0:
        header_text = "\n".join(lines[:first_task_idx]).rstrip()
        header = (header_text + "\n\n") if header_text else ""
    else:
        header = ""

    tasks = []
    for i, (start_idx, task_id, is_done) in enumerate(task_start_indices):
        end_idx = task_start_indices[i + 1][0] if i + 1 < len(task_start_indices) else len(lines)
        task_block_lines = lines[start_idx:end_idx]
        # Trim trailing blank lines in block
        while task_block_lines and not task_block_lines[-1].strip():
            task_block_lines.pop()
        raw_text = "\n".join(task_block_lines)
        tasks.append({
            "task_id": task_id,
            "is_completed": is_done,
            "priority": _parse_priority(task_block_lines),
            "depends": _parse_depends(task_block_lines),
            "raw_text": raw_text,
        })

    return header, tasks


def load_existing_archive_ids(archive_path: str) -> set:
    """Extract set of task IDs already present in the archive file."""
    if not os.path.isfile(archive_path):
        return set()
    try:
        with open(archive_path, "r", encoding="utf-8") as f:
            content = f.read()
        ids = set(re.findall(r'^- \[(?:x| )\] \*\*([A-Za-z0-9_-]+)', content, flags=re.MULTILINE | re.IGNORECASE))
        return ids
    except Exception:
        return set()


def archive_backlog(
    backlog_path: str,
    archive_path: str,
    keep_recent: int = 0,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Archive completed tasks from backlog to archive file.
    
    Returns summary dictionary with counts and status.
    """
    if not os.path.isfile(backlog_path):
        return {
            "success": False,
            "error": f"Backlog file not found: {backlog_path}",
            "archived_count": 0,
            "active_count": 0,
            "kept_completed_count": 0,
        }

    with open(backlog_path, "r", encoding="utf-8") as f:
        content = f.read()

    header, tasks = parse_backlog_content(content)
    if not tasks:
        return {
            "success": True,
            "message": "No tasks found in backlog.",
            "archived_count": 0,
            "active_count": 0,
            "kept_completed_count": 0,
        }

    completed_tasks = [t for t in tasks if t["is_completed"]]
    active_tasks = [t for t in tasks if not t["is_completed"]]

    if keep_recent > 0 and len(completed_tasks) > keep_recent:
        to_archive = completed_tasks[:-keep_recent]
        to_keep_completed = completed_tasks[-keep_recent:]
    elif keep_recent > 0:
        to_archive = []
        to_keep_completed = completed_tasks
    else:
        to_archive = completed_tasks
        to_keep_completed = []

    if not to_archive:
        return {
            "success": True,
            "message": "No completed tasks to archive.",
            "archived_count": 0,
            "active_count": len(active_tasks),
            "kept_completed_count": len(to_keep_completed),
        }

    existing_archive_ids = load_existing_archive_ids(archive_path)
    new_archive_tasks = [t for t in to_archive if t["task_id"] not in existing_archive_ids]

    # Reconstruct updated backlog
    remaining_tasks = to_keep_completed + active_tasks
    if remaining_tasks:
        tasks_text = "\n\n".join(t["raw_text"] for t in remaining_tasks) + "\n"
        updated_backlog_content = (header + tasks_text) if header else tasks_text
    else:
        updated_backlog_content = (header.rstrip() + "\n") if header.strip() else ""

    # Reconstruct/append archive content
    if os.path.isfile(archive_path):
        with open(archive_path, "r", encoding="utf-8") as f:
            archive_content = f.read()
        if not archive_content.endswith("\n"):
            archive_content += "\n"
        if new_archive_tasks:
            archive_content += "\n" + "\n\n".join(t["raw_text"] for t in new_archive_tasks) + "\n"
    else:
        archive_content = DEFAULT_ARCHIVE_HEADER
        if not archive_content.endswith("\n"):
            archive_content += "\n"
        if new_archive_tasks:
            archive_content += "\n" + "\n\n".join(t["raw_text"] for t in new_archive_tasks) + "\n"

    if not dry_run:
        archive_dir = os.path.dirname(os.path.abspath(archive_path))
        if archive_dir and not os.path.exists(archive_dir):
            os.makedirs(archive_dir, exist_ok=True)
        with open(archive_path, "w", encoding="utf-8") as f:
            f.write(archive_content)

        backlog_dir = os.path.dirname(os.path.abspath(backlog_path))
        if backlog_dir and not os.path.exists(backlog_dir):
            os.makedirs(backlog_dir, exist_ok=True)
        with open(backlog_path, "w", encoding="utf-8") as f:
            f.write(updated_backlog_content)

    return {
        "success": True,
        "archived_count": len(to_archive),
        "newly_written_to_archive": len(new_archive_tasks),
        "active_count": len(active_tasks),
        "kept_completed_count": len(to_keep_completed),
        "dry_run": dry_run,
        "backlog_path": backlog_path,
        "archive_path": archive_path,
    }


def reorder_backlog(
    backlog_path: str,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Reorder active backlog tasks by priority (P0-P3) and Depends: constraints.

    Uses Kahn's topological sort with a min-heap keyed by (priority, original_index)
    so dependencies are always scheduled first, higher priorities run earlier,
    equal-priority tasks preserve relative order, and dependency cycles are
    detected without modifying the backlog file.
    """
    if not os.path.isfile(backlog_path):
        return {
            "success": False,
            "error": f"Backlog file not found: {backlog_path}",
            "reordered_count": 0,
            "ordered_ids": [],
        }

    with open(backlog_path, "r", encoding="utf-8") as f:
        content = f.read()

    header, tasks = parse_backlog_content(content)
    if not tasks:
        return {
            "success": True,
            "message": "No tasks found in backlog.",
            "reordered_count": 0,
            "ordered_ids": [],
            "changed": False,
            "dry_run": dry_run,
            "backlog_path": backlog_path,
        }

    completed_tasks = [t for t in tasks if t["is_completed"]]
    active_tasks = [t for t in tasks if not t["is_completed"]]

    active_by_id: Dict[str, Tuple[int, Dict[str, Any]]] = {}
    for idx, task in enumerate(active_tasks):
        if task["task_id"] not in active_by_id:
            active_by_id[task["task_id"]] = (idx, task)

    in_degree: Dict[str, int] = {t["task_id"]: 0 for t in active_tasks}
    dependents: Dict[str, List[str]] = {t["task_id"]: [] for t in active_tasks}

    for task in active_tasks:
        tid = task["task_id"]
        for dep_id in task.get("depends", []):
            if dep_id in active_by_id:
                in_degree[tid] += 1
                dependents[dep_id].append(tid)

    heap: List[Tuple[int, int, str]] = []
    for idx, task in enumerate(active_tasks):
        tid = task["task_id"]
        if in_degree[tid] == 0:
            heapq.heappush(heap, (task.get("priority", DEFAULT_PRIORITY), idx, tid))

    ordered_active: List[Dict[str, Any]] = []
    visited = set()
    while heap:
        _, _, tid = heapq.heappop(heap)
        if tid in visited:
            continue
        visited.add(tid)
        ordered_active.append(active_by_id[tid][1])
        for dep_tid in dependents[tid]:
            in_degree[dep_tid] -= 1
            if in_degree[dep_tid] == 0:
                dep_idx, dep_task = active_by_id[dep_tid]
                heapq.heappush(
                    heap,
                    (dep_task.get("priority", DEFAULT_PRIORITY), dep_idx, dep_tid),
                )

    if len(ordered_active) < len(active_tasks):
        cycle_ids = [t["task_id"] for t in active_tasks if t["task_id"] not in visited]
        return {
            "success": False,
            "error": f"Dependency cycle detected involving: {', '.join(cycle_ids)}",
            "cycle": cycle_ids,
            "reordered_count": 0,
            "ordered_ids": [],
            "dry_run": dry_run,
            "backlog_path": backlog_path,
        }

    remaining_tasks = completed_tasks + ordered_active
    tasks_text = "\n\n".join(t["raw_text"] for t in remaining_tasks) + "\n"
    updated_content = (header + tasks_text) if header else tasks_text
    changed = updated_content != content

    if not dry_run and changed:
        with open(backlog_path, "w", encoding="utf-8") as f:
            f.write(updated_content)

    return {
        "success": True,
        "reordered_count": len(ordered_active),
        "ordered_ids": [t["task_id"] for t in remaining_tasks],
        "changed": changed,
        "dry_run": dry_run,
        "backlog_path": backlog_path,
    }


def main():
    parser = argparse.ArgumentParser(
        description="AMASE Backlog Archival Engine - Move completed tasks to BACKLOG_ARCHIVE.md"
    )
    parser.add_argument("--repo", default=".", help="Path to repository root")
    parser.add_argument("--backlog", default=None, help="Path to BACKLOG.md (default: <repo>/BACKLOG.md)")
    parser.add_argument("--archive", default=None, help="Path to BACKLOG_ARCHIVE.md (default: <repo>/BACKLOG_ARCHIVE.md)")
    parser.add_argument("--keep-recent", type=int, default=0, help="Number of completed tasks to retain in active backlog (default: 0)")
    parser.add_argument("--dry-run", action="store_true", help="Preview archival changes without modifying files")
    parser.add_argument("--reorder", action="store_true", help="Reorder active tasks by priority (P0-P3) and Depends: constraints")

    args = parser.parse_args()

    repo_dir = os.path.abspath(args.repo)
    backlog_path = os.path.abspath(args.backlog) if args.backlog else os.path.join(repo_dir, "BACKLOG.md")
    archive_path = os.path.abspath(args.archive) if args.archive else os.path.join(repo_dir, "BACKLOG_ARCHIVE.md")

    if args.reorder:
        result = reorder_backlog(backlog_path=backlog_path, dry_run=args.dry_run)
        if not result.get("success"):
            print(f"[-] Error: {result.get('error', 'Reorder failed')}", file=sys.stderr)
            sys.exit(1)
        prefix = "[DRY-RUN] " if args.dry_run else "[+] "
        print(f"{prefix}Reordered {result['reordered_count']} active tasks in {backlog_path}.")
        return

    result = archive_backlog(
        backlog_path=backlog_path,
        archive_path=archive_path,
        keep_recent=args.keep_recent,
        dry_run=args.dry_run,
    )

    if not result.get("success"):
        print(f"[-] Error: {result.get('error', 'Archival failed')}", file=sys.stderr)
        sys.exit(1)

    archived = result["archived_count"]
    active = result["active_count"]
    prefix = "[DRY-RUN] " if args.dry_run else "[+] "
    print(f"{prefix}Archived {archived} completed tasks to {archive_path}. Active tasks remaining: {active}.")


if __name__ == "__main__":
    main()
