#!/usr/bin/env python3
"""AMASE Backlog Archival Engine.

Archives completed tasks (- [x]) from BACKLOG.md to BACKLOG_ARCHIVE.md
while preserving active tasks (- [ ]) in BACKLOG.md, reducing context bloat.

Usage:
    python3 scripts/archive_backlog.py --help
    python3 scripts/archive_backlog.py [--repo <dir>] [--backlog <path>] [--archive <path>] [--keep-recent <n>] [--dry-run]
"""

import argparse
import os
import re
import sys
from typing import List, Tuple, Dict, Any


DEFAULT_ARCHIVE_HEADER = """# AMASE Backlog Archive

Archived completed tasks from BACKLOG.md.
Maintained autonomously to keep active task context dense and under token budgets.

---

## Archived Tasks
"""


def parse_backlog_content(content: str) -> Tuple[str, List[Dict[str, Any]]]:
    """Parse backlog markdown content into header and structured task items.
    
    Returns:
        (header_text, list_of_tasks)
        where each task is a dict:
        {
            'task_id': str,
            'is_completed': bool,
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


def main():
    parser = argparse.ArgumentParser(
        description="AMASE Backlog Archival Engine - Move completed tasks to BACKLOG_ARCHIVE.md"
    )
    parser.add_argument("--repo", default=".", help="Path to repository root")
    parser.add_argument("--backlog", default=None, help="Path to BACKLOG.md (default: <repo>/BACKLOG.md)")
    parser.add_argument("--archive", default=None, help="Path to BACKLOG_ARCHIVE.md (default: <repo>/BACKLOG_ARCHIVE.md)")
    parser.add_argument("--keep-recent", type=int, default=0, help="Number of completed tasks to retain in active backlog (default: 0)")
    parser.add_argument("--dry-run", action="store_true", help="Preview archival changes without modifying files")

    args = parser.parse_args()

    repo_dir = os.path.abspath(args.repo)
    backlog_path = os.path.abspath(args.backlog) if args.backlog else os.path.join(repo_dir, "BACKLOG.md")
    archive_path = os.path.abspath(args.archive) if args.archive else os.path.join(repo_dir, "BACKLOG_ARCHIVE.md")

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
