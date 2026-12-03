#!/usr/bin/env python3
"""Structured Task Milestone Banner Script.

Renders compact, structured status cards at task start and
task completion/failure.

Usage:
    python3 scripts/task_banner.py --help
    python3 scripts/task_banner.py --task-start TASK_ID TITLE MODE WORKTREE BRANCH FILES_MODIFIED
    python3 scripts/task_banner.py --task-validate TASK_ID TITLE MODE WORKTREE BRANCH FILES_MODIFIED
    python3 scripts/task_banner.py --task-complete TASK_ID TITLE MODE WORKTREE BRANCH FILES_MODIFIED
    python3 scripts/task_banner.py --task-fail TASK_ID TITLE MODE WORKTREE BRANCH FILES_MODIFIED REASON
"""

import argparse
import os
import sys

GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
RED = "\033[91m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"

STATUS_STYLES = {
    "start": ("STARTED", CYAN),
    "validate": ("VALIDATING", YELLOW),
    "complete": ("COMPLETED", GREEN),
    "fail": ("FAILED", RED),
}


def _format_progress(done, total):
    pct = int((done / total) * 100) if total > 0 else 0
    return f"{done}/{total} ({pct}%)"


def _format_duration(duration):
    if not duration:
        return "--"
    if isinstance(duration, (int, float)):
        secs_total = max(0, int(duration))
        if secs_total < 60:
            return f"{secs_total}s"
        mins = secs_total // 60
        secs = secs_total % 60
        return f"{mins}:{secs:02d}m"
    return str(duration)


def _render_card(
    task_id,
    title,
    model,
    worktree,
    branch,
    files_modified,
    done,
    total,
    duration,
    reason="",
    status="start",
    use_ansi=True,
):
    status_label, color = STATUS_STYLES.get(status, ("FAILED", RED))
    c_start = f"{BOLD}{color}" if use_ansi else ""
    c_label = BOLD if use_ansi else ""
    c_dim = DIM if use_ansi else ""
    c_reset = RESET if use_ansi else ""

    header = f"AMASE TASK BANNER - {task_id}"
    border = "━" * max(len(header), 40)
    pending = max(total - done, 0)

    lines = [
        f"{c_start}{border}{c_reset}",
        f"{c_start}{header}{c_reset}",
        f"{c_start}{border}{c_reset}",
        f"{c_label}ID:{c_reset}       {task_id}",
        f"{c_label}Title:{c_reset}    {title}",
        f"{c_label}Model:{c_reset}    {model}",
        f"{c_label}Worktree:{c_reset} {worktree}",
        f"{c_label}Branch:{c_reset}   {branch}",
        f"{c_label}Files:{c_reset}    {files_modified}",
        f"{c_label}Duration:{c_reset} {_format_duration(duration)}",
        f"{c_label}Progress:{c_reset} {_format_progress(done, total)} | {c_dim}{pending} pending{c_reset}",
        f"{c_label}Status:{c_reset}   {c_start}{status_label}{c_reset}",
    ]
    if status == "fail" and reason:
        lines.append(f"{c_label}Reason:{c_reset}   {color if use_ansi else ''}{reason}{c_reset}")
    lines.append(f"{c_start}{border}{c_reset}")
    lines.append("")

    return "\n".join(lines)


def _banner(
    task_id,
    title,
    model,
    worktree,
    branch,
    files_modified,
    done,
    total,
    duration,
    status,
    reason="",
    use_ansi=True,
):
    done = max(done, 0)
    total = max(total, 1)
    return _render_card(
        task_id,
        title,
        model,
        worktree,
        branch,
        files_modified,
        done,
        total,
        duration,
        reason,
        status,
        use_ansi=use_ansi,
    )


def main():
    parser = argparse.ArgumentParser(
        description="Structured Task Milestone Banner Script",
    )
    parser.add_argument(
        "--task-start",
        nargs=6,
        metavar=("TASK_ID", "TITLE", "MODE", "WORKTREE", "BRANCH", "FILES_MODIFIED"),
        help="Render start banner",
    )
    parser.add_argument(
        "--task-validate",
        nargs=6,
        metavar=("TASK_ID", "TITLE", "MODE", "WORKTREE", "BRANCH", "FILES_MODIFIED"),
        help="Render test validation banner",
    )
    parser.add_argument(
        "--task-complete",
        nargs=6,
        metavar=("TASK_ID", "TITLE", "MODE", "WORKTREE", "BRANCH", "FILES_MODIFIED"),
        help="Render completion banner",
    )
    parser.add_argument(
        "--task-fail",
        nargs=7,
        metavar=("TASK_ID", "TITLE", "MODE", "WORKTREE", "BRANCH", "FILES_MODIFIED", "REASON"),
        help="Render failure banner",
    )
    parser.add_argument("--done", type=int, default=None, help="Completed task count")
    parser.add_argument("--total", type=int, default=None, help="Total task count")
    parser.add_argument("--duration", type=int, default=None, help="Elapsed duration in seconds")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI color codes")

    args = parser.parse_args()
    use_ansi = not args.no_color and not os.environ.get("NO_COLOR")

    if args.task_start:
        task_id, title, model, worktree, branch, files_modified = args.task_start
        done = 0 if args.done is None else args.done
        total = 5 if args.total is None else args.total
        duration = 0 if args.duration is None else args.duration
        status = "start"
        reason = ""
    elif args.task_validate:
        task_id, title, model, worktree, branch, files_modified = args.task_validate
        done = 2 if args.done is None else args.done
        total = 5 if args.total is None else args.total
        duration = 0 if args.duration is None else args.duration
        status = "validate"
        reason = ""
    elif args.task_complete:
        task_id, title, model, worktree, branch, files_modified = args.task_complete
        done = 4 if args.done is None else args.done
        total = 5 if args.total is None else args.total
        duration = 125 if args.duration is None else args.duration
        status = "complete"
        reason = ""
    elif args.task_fail:
        task_id, title, model, worktree, branch, files_modified, reason = args.task_fail
        done = 2 if args.done is None else args.done
        total = 5 if args.total is None else args.total
        duration = 60 if args.duration is None else args.duration
        status = "fail"
    else:
        parser.print_help()
        sys.exit(1)

    print(
        _banner(
            task_id=task_id,
            title=title,
            model=model,
            worktree=worktree,
            branch=branch,
            files_modified=files_modified,
            done=done,
            total=total,
            duration=duration,
            status=status,
            reason=reason,
            use_ansi=use_ansi,
        )
    )


if __name__ == "__main__":
    main()