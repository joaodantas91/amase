#!/usr/bin/env python3
"""
Project Manager (pm) Persona Runner
Decomposes user objectives and project status into 1-3 minimal, atomic,
verifiable vertical-slice tasks grounded in real repository files and scope.
"""
import argparse
import os
import re
import sys
import time

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ORCHESTRATOR_ROOT = os.path.dirname(SCRIPTS_DIR)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import defer
from fleet import get_last_usage, query_fleet
import scout
import status as status_mod
from telemetry import record as record_telemetry

MODEL = os.getenv("PM_MODEL", "")
ACCEPTED_DECISIONS_MAX_CHARS = 800


def _resolve_task_state_dir(
    backlog_path: str = "",
    repo_dir: str | None = None,
) -> str | None:
    """Resolve the directory containing BACKLOG_ARCHIVE.md and .amase/last_task_id."""
    if backlog_path:
        return os.path.dirname(os.path.abspath(backlog_path))
    if repo_dir:
        return os.path.abspath(repo_dir)
    return None


def _max_task_id_in_text(text: str) -> int:
    """Return the highest numeric TASK-XX integer found in markdown text."""
    max_num = 0
    for task_id in scout.extract_task_ids(text):
        match = re.match(r"^TASK-(\d+)$", task_id)
        if match:
            max_num = max(max_num, int(match.group(1)))
    return max_num


def _read_last_task_id(counter_path: str | None) -> int:
    """Read the monotonic task ID counter from .amase/last_task_id if present."""
    if not counter_path or not os.path.isfile(counter_path):
        return 0
    try:
        with open(counter_path, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read().strip()
    except OSError:
        return 0
    match = re.match(r"^(?:TASK-)?(\d+)$", raw, flags=re.IGNORECASE)
    return int(match.group(1)) if match else 0


def _update_last_task_id(
    backlog_path: str,
    written_text: str,
    repo_dir: str | None = None,
) -> None:
    """Persist the highest issued TASK-XX number to .amase/last_task_id monotonically."""
    state_dir = _resolve_task_state_dir(backlog_path=backlog_path, repo_dir=repo_dir)
    written_max = _max_task_id_in_text(written_text)
    if not state_dir or written_max <= 0:
        return
    counter_path = os.path.join(state_dir, ".amase", "last_task_id")
    new_last = max(_read_last_task_id(counter_path), written_max)
    os.makedirs(os.path.dirname(counter_path), exist_ok=True)
    with open(counter_path, "w", encoding="utf-8") as f:
        f.write(f"TASK-{new_last:02d}\n")


def next_task_number(
    backlog_text: str = "",
    repo_dir: str | None = None,
    backlog_path: str = "",
    archive_text: str = "",
    archive_path: str | None = None,
    counter_path: str | None = None,
) -> int:
    """Return the next sequential integer task number across backlog, archive, and counter."""
    state_dir = _resolve_task_state_dir(backlog_path=backlog_path, repo_dir=repo_dir)

    resolved_backlog = backlog_text
    if not resolved_backlog:
        candidate_backlog = backlog_path or (
            os.path.join(state_dir, "BACKLOG.md") if state_dir else ""
        )
        if candidate_backlog and os.path.isfile(candidate_backlog):
            resolved_backlog = scout._read_slice(candidate_backlog, max_chars=200000)

    resolved_archive = archive_text
    if not resolved_archive:
        candidate_archive = archive_path or (
            os.path.join(state_dir, "BACKLOG_ARCHIVE.md") if state_dir else ""
        )
        if candidate_archive and os.path.isfile(candidate_archive):
            resolved_archive = scout._read_slice(candidate_archive, max_chars=2000000)

    resolved_counter = counter_path or (
        os.path.join(state_dir, ".amase", "last_task_id") if state_dir else None
    )

    max_num = max(
        _max_task_id_in_text(resolved_backlog),
        _max_task_id_in_text(resolved_archive),
        _read_last_task_id(resolved_counter),
    )
    return max_num + 1


def format_toon_list(name: str, items: list[str], delimiter: str = "\t") -> str:
    """Format a list of strings as a compact TOON/TSV single-line array."""
    cleaned = [" ".join(str(item).split()) for item in items if str(item).strip()]
    if not cleaned:
        return ""
    return f"{name}[{len(cleaned)}]: {delimiter.join(cleaned)}"


def _accepted_marker_blocks(lines: list[str]) -> list[str]:
    """Collect [ACCEPTED] decision entries with their indented detail lines."""
    blocks: list[str] = []
    idx = 0
    while idx < len(lines):
        if not re.search(r"\[ACCEPTED\]", lines[idx], flags=re.IGNORECASE):
            idx += 1
            continue
        block = [lines[idx].rstrip()]
        end = idx + 1
        while end < len(lines) and lines[end].startswith((" ", "\t")):
            block.append(lines[end].rstrip())
            end += 1
        blocks.append("\n".join(block).strip())
        idx = end
    return [block for block in blocks if block]


def _accepted_heading_section(lines: list[str]) -> str:
    """Return body lines under an 'ACCEPTED' markdown heading, if present."""
    heading_re = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
    for idx, line in enumerate(lines):
        match = heading_re.match(line.strip())
        if not match:
            continue
        level = len(match.group(1))
        title = match.group(2).lower()
        if "accepted" not in title and "decision" not in title:
            continue
        body: list[str] = []
        for following in lines[idx + 1:]:
            next_heading = heading_re.match(following.strip())
            if next_heading and len(next_heading.group(1)) <= level:
                break
            body.append(following.rstrip())
        section = "\n".join(body).strip()
        if section:
            return section
    return ""


def _extract_accepted_decisions(
    discovery_path: str = "",
    repo_dir: str = ".",
    max_chars: int = ACCEPTED_DECISIONS_MAX_CHARS,
) -> str:
    """Extract a capped ACCEPTED decisions slice from .amase/discovery.md."""
    path = discovery_path or os.path.join(repo_dir, ".amase", "discovery.md")
    raw = scout._read_slice(path, max_chars=50000)
    if not raw:
        return ""
    lines = raw.splitlines()

    blocks = _accepted_marker_blocks(lines)
    if blocks:
        text = "\n".join(blocks)
        if len(text) > max_chars:
            kept: list[str] = []
            for block in reversed(blocks):
                candidate = "\n".join([block] + kept)
                if len(candidate) > max_chars:
                    break
                kept.insert(0, block)
            text = "\n".join(kept) if kept else blocks[-1][-max_chars:]
        return text

    section = _accepted_heading_section(lines)
    if not section:
        return ""
    if len(section) > max_chars:
        return section[-max_chars:]
    return section


def collect_status_summary(repo_dir: str, status_input: str = "") -> str:
    """Resolve status context from explicit text/file or live repository inspection."""
    if status_input:
        if os.path.isfile(status_input):
            return scout._read_slice(status_input, max_chars=1500)
        return status_input.strip()[:1500]

    ptype = status_mod.detect_project_type(repo_dir)
    git_state = status_mod.get_git_state(repo_dir)
    next_task, pending_count, total = status_mod.get_backlog_stats(repo_dir)
    parts = [
        f"Project: {ptype}",
        f"Tree: {git_state}",
        f"Backlog: {total - pending_count}/{total} done, {pending_count} pending",
    ]
    if next_task:
        parts.append(f"Next: {next_task}")
    return " | ".join(parts)


def _collect_prompt_context(
    backlog_path: str = "",
    scope_path: str = "",
    status_input: str = "",
    repo_dir: str = ".",
    discovery_path: str = "",
) -> tuple[int, str]:
    """Assemble shared status, scope, repo files, and backlog context sections."""
    scope = scout._read_slice(scope_path, max_chars=1500)
    full_backlog = scout._read_slice(backlog_path, max_chars=200000)
    status_summary = collect_status_summary(repo_dir, status_input)
    accepted_decisions = _extract_accepted_decisions(
        discovery_path=discovery_path,
        repo_dir=repo_dir,
    )

    next_num = next_task_number(full_backlog, backlog_path=backlog_path, repo_dir=repo_dir)
    existing_titles = scout.extract_all_backlog_titles(full_backlog)
    recent_titles = existing_titles[-25:]
    backlog_tail = full_backlog[-1200:] if len(full_backlog) > 1200 else full_backlog

    files = [
        path for path in scout.list_repo_files(repo_dir=repo_dir, limit=40)
        if not defer.is_blocked_path(
            path,
            scope_path=scope_path or None,
            discovery_path=discovery_path or None,
            repo_dir=repo_dir,
        )
    ]
    scope_section = (
        f"\nPROJECT SCOPE BOUNDARIES (STRICTLY ENFORCE):\n{scope}\n"
        if scope else ""
    )
    status_section = f"\nPROJECT STATUS: {status_summary}\n" if status_summary else ""
    decisions_section = (
        f"\nACCEPTED DECISIONS (.amase/discovery.md):\n{accepted_decisions}\n"
        if accepted_decisions else ""
    )
    files_toon = format_toon_list("files", files)
    files_section = (
        f"\nEXISTING REPOSITORY FILES (via git ls-files):\n{files_toon}\n"
        if files_toon else ""
    )
    titles_toon = format_toon_list("titles", recent_titles)
    existing_section = (
        f"\nEXISTING BACKLOG TITLES (DO NOT DUPLICATE):\n{titles_toon}\n"
        if titles_toon else ""
    )
    backlog_section = f"\nRECENT BACKLOG:\n{backlog_tail}\n" if backlog_tail else ""
    context_sections = f"{status_section}{scope_section}{decisions_section}{files_section}{existing_section}{backlog_section}"
    return next_num, context_sections


def build_decomposition_prompt(
    objective: str,
    backlog_path: str = "",
    scope_path: str = "",
    status_input: str = "",
    repo_dir: str = ".",
    discovery_path: str = "",
) -> str:
    """Assemble a compact prompt grounded in objective, status, scope, backlog, and git ls-files."""
    next_num, context_sections = _collect_prompt_context(
        backlog_path=backlog_path,
        scope_path=scope_path,
        status_input=status_input,
        repo_dir=repo_dir,
        discovery_path=discovery_path,
    )

    return f"""You are the Project Manager (pm) persona.
Decompose the user objective into minimal, atomic, verifiable vertical-slice tasks (max 2 files per task).
Start numbering new tasks at TASK-{next_num:02d}.
Strictly obey PROJECT SCOPE BOUNDARIES, reference real paths from EXISTING REPOSITORY FILES (or allowed new modules/tests), and do NOT duplicate EXISTING BACKLOG TITLES.

USER OBJECTIVE:
{objective.strip()}
{context_sections}
Respond ONLY with markdown tasks in this exact format:
- [ ] **TASK-{next_num:02d}: <Title>**
  - **Goal:** <Goal in 1 sentence>
  - **Files:** <Exact target files (max 2)>
  - **Depends:** <Comma-separated prerequisite TASK-XX ids, or none>
  - **Traces:** <Objective, discovery, or evidence reference for goal traceability, or none>
  - **Decision:** <Optional one-line accepted decision; omit when not important>
  - **Criteria:** <Deterministic command/test verification exiting 0>
"""


def build_split_prompt(
    task_block: str,
    backlog_path: str = "",
    scope_path: str = "",
    status_input: str = "",
    repo_dir: str = ".",
    discovery_path: str = "",
) -> str:
    """Assemble a compact prompt to decompose a failed backlog task into smaller atomic sub-tasks."""
    next_num, context_sections = _collect_prompt_context(
        backlog_path=backlog_path,
        scope_path=scope_path,
        status_input=status_input,
        repo_dir=repo_dir,
        discovery_path=discovery_path,
    )

    return f"""You are the Project Manager (pm) persona.
The following backlog task failed during execution and must be split into 2-3 smaller, atomic, independently verifiable vertical-slice sub-tasks (max 2 files per sub-task).
Start numbering new sub-tasks at TASK-{next_num:02d}.
Strictly obey PROJECT SCOPE BOUNDARIES, reference real paths from EXISTING REPOSITORY FILES (or allowed new modules/tests), and do NOT duplicate EXISTING BACKLOG TITLES.

FAILED BACKLOG TASK TO SPLIT:
{task_block.strip()}
{context_sections}
Respond ONLY with 2-3 smaller markdown tasks in this exact format:
- [ ] **TASK-{next_num:02d}: <Title>**
  - **Goal:** <Goal in 1 sentence>
  - **Files:** <Exact target files (max 2)>
  - **Depends:** <Comma-separated prerequisite TASK-XX ids (e.g. the first sub-task), or none>
  - **Traces:** <Reference to the failed task or evidence being split, or none>
  - **Decision:** <Optional one-line accepted decision; omit when not important>
  - **Criteria:** <Deterministic command/test verification exiting 0>
"""


def _assign_task_id(block_text: str, new_id: str) -> str:
    """Replace the TASK-XX identifier in a task block header line."""
    lines = block_text.splitlines()
    if not lines:
        return block_text
    lines[0] = re.sub(
        r"^(- \[ \] \*\*)TASK-[0-9A-Z-]+(:?\s*)",
        rf"\1{new_id}\2",
        lines[0],
        count=1,
    )
    return "\n".join(lines)


def _has_unbalanced_quotes(text: str) -> str | None:
    """Return a reason string if text contains unbalanced quotes or backticks."""
    cleaned_double = text.replace('\\"', "")
    if cleaned_double.count('"') % 2 != 0:
        return 'unbalanced double quote (")'
    if text.count("`") % 2 != 0:
        return "unbalanced backtick (`)"
    # Ignore intra-word apostrophes (e.g. don't, user's) when checking single quotes.
    single_stripped = re.sub(r"(?<=[A-Za-z0-9])'(?=[A-Za-z0-9])", "", text)
    if single_stripped.count("'") % 2 != 0:
        return "unbalanced single quote (')"
    return None


def _task_field_value(block_text: str, field: str) -> str | None:
    """Return the value of an optional single-line task field, or None if absent."""
    match = re.search(
        rf"^\s*-\s*\*\*{field}:\*\*\s*(.*)$", block_text, flags=re.MULTILINE
    )
    return match.group(1).strip() if match else None


def _validate_depends_value(
    depends: str,
    block_text: str,
) -> str | None:
    """Return a reason string when a Depends value is malformed or self-referencing."""
    if depends.lower() == "none":
        return None
    self_id_match = re.match(r"^- \[ \] \*\*(TASK-\d+):", block_text)
    self_id = self_id_match.group(1) if self_id_match else ""
    for token in re.split(r"[\s,]+", depends):
        token = token.strip("`*[]().,;")
        if not token:
            continue
        if not re.fullmatch(r"TASK-\d+", token):
            return f"invalid Depends reference: {token}"
        if token == self_id:
            return f"self-referencing Depends entry: {token}"
    return None


def validate_task_block(
    block_text: str,
    scope_path: str | None = None,
    discovery_path: str | None = None,
    repo_dir: str | None = None,
) -> tuple[bool, str]:
    """Validate a TASK-XX markdown block for balanced quotes, complete Criteria, optional
    Depends/Traces/Decision fields, and unblocked Files."""
    if not block_text or not block_text.strip():
        return False, "empty task block"

    quote_err = _has_unbalanced_quotes(block_text)
    if quote_err:
        return False, quote_err

    criteria_match = re.search(
        r"^\s*-\s*\*\*Criteria:\*\*\s*(.*)$", block_text, flags=re.MULTILINE
    )
    if not criteria_match:
        return False, "missing Criteria field"

    criteria = criteria_match.group(1).strip()
    if not criteria:
        return False, "empty Criteria string"

    if criteria.endswith(("...", "…", "\\", "&&", "||", "|")):
        return False, "truncated Criteria string"

    for field in ("Depends", "Traces", "Decision"):
        value = _task_field_value(block_text, field)
        if value is None:
            continue
        if not value:
            return False, f"empty {field} string"
        if value.endswith(("...", "…", "\\", "&&", "||", "|")):
            return False, f"truncated {field} string"
        if field == "Depends":
            depends_err = _validate_depends_value(value, block_text)
            if depends_err:
                return False, depends_err

    file_entries = scout.extract_task_files(block_text)
    if len(file_entries) > 2:
        return False, f"exceeds max 2 files atomicity guard ({len(file_entries)} files)"

    blocked_path = scout.find_blocked_task_path(
        block_text,
        scope_path=scope_path,
        discovery_path=discovery_path,
        repo_dir=repo_dir or ".",
    )
    if blocked_path:
        return False, f"touches blocked or deferred path: {blocked_path}"

    return True, ""


def validate_task_blocks(
    blocks_text: str,
    scope_path: str | None = None,
    discovery_path: str | None = None,
    repo_dir: str | None = None,
) -> tuple[bool, str]:
    """Validate all TASK-XX blocks in a markdown string before writing."""
    blocks = scout.extract_task_blocks(blocks_text or "")
    if not blocks:
        return False, "no valid TASK-XX blocks found"
    for block in blocks:
        ok, reason = validate_task_block(
            block["text"],
            scope_path=scope_path,
            discovery_path=discovery_path,
            repo_dir=repo_dir,
        )
        if not ok:
            return False, f"{block['id']}: {reason}"
    return True, ""


def _normalize_task_id(task_id: str) -> str:
    """Normalize a raw TASK_ID input (e.g. '2' -> 'TASK-02')."""
    norm_id = task_id.strip().upper()
    if re.fullmatch(r"\d+", norm_id):
        norm_id = f"TASK-{int(norm_id):02d}"
    return norm_id


def _find_pending_task_span(
    backlog_path: str, task_id: str, action: str = "modified"
) -> tuple[bool, str, dict | None]:
    """Locate a pending TASK-XX block's line span in backlog_path."""
    norm_id = _normalize_task_id(task_id)
    if not norm_id:
        return False, "empty TASK_ID", None

    if not os.path.isfile(backlog_path):
        return False, f"Backlog file not found: {backlog_path}", None

    with open(backlog_path, "r") as f:
        lines = f.read().splitlines(keepends=True)

    pending_pat = re.compile(rf"^- \[ \] \*\*{re.escape(norm_id)}(?::|\*\*|\s)")
    done_pat = re.compile(rf"^- \[[xX]\] \*\*{re.escape(norm_id)}(?::|\*\*|\s)")

    start = None
    for idx, line in enumerate(lines):
        if pending_pat.match(line):
            start = idx
            break
        if done_pat.match(line):
            return False, f"Task {norm_id} is already completed and cannot be {action}.", None

    if start is None:
        return False, f"Pending task {norm_id} not found in {backlog_path}.", None

    end = start + 1
    while end < len(lines) and (lines[end].startswith("  ") or lines[end].startswith("\t")):
        end += 1
    block_text = "".join(lines[start:end]).rstrip("\r\n")
    if end < len(lines) and lines[end].strip() == "":
        end += 1

    return True, "", {
        "norm_id": norm_id,
        "lines": lines,
        "start": start,
        "end": end,
        "block_text": block_text,
    }


def remove_pending_task(
    backlog_path: str, task_id: str, dry_run: bool = False
) -> tuple[bool, str]:
    """Delete a pending TASK-XX block from backlog_path; refuse completed or missing tasks."""
    ok, msg, span = _find_pending_task_span(backlog_path, task_id, action="removed")
    if not ok or span is None:
        return False, msg

    if not dry_run:
        lines = span["lines"]
        with open(backlog_path, "w") as f:
            f.write("".join(lines[:span["start"]] + lines[span["end"]:]))

    return True, f"Removed pending task {span['norm_id']}."


def sanitize_decomposed_tasks(
    raw_output: str,
    backlog_text: str = "",
    max_tasks: int | None = None,
    backlog_path: str = "",
    repo_dir: str | None = None,
    scope_path: str | None = None,
    discovery_path: str | None = None,
) -> list[str]:
    """Filter, validate, deduplicate against backlog, and normalize IDs for task blocks."""
    blocks = scout.extract_task_blocks(raw_output or "")
    existing_ids = scout.extract_task_ids(backlog_text)
    existing_titles = scout.extract_all_backlog_titles(backlog_text)
    next_num = next_task_number(
        backlog_text,
        backlog_path=backlog_path,
        repo_dir=repo_dir,
    )
    resolved_repo_dir = repo_dir or _resolve_task_state_dir(backlog_path, repo_dir) or "."
    used_ids = set(existing_ids)

    accepted: list[str] = []
    for block in blocks:
        is_valid, _ = validate_task_block(
            block["text"],
            scope_path=scope_path,
            discovery_path=discovery_path,
            repo_dir=resolved_repo_dir,
        )
        if not is_valid:
            continue
        if scout.is_duplicate_title(block["title"], existing_titles):
            continue

        task_id = block["id"]
        num_match = re.match(r"^TASK-(\d+)$", task_id)
        if not num_match or task_id in used_ids or int(num_match.group(1)) < next_num:
            while f"TASK-{next_num:02d}" in used_ids:
                next_num += 1
            task_id = f"TASK-{next_num:02d}"
            text = _assign_task_id(block["text"], task_id)
            next_num += 1
        else:
            text = block["text"]
            next_num = max(next_num, int(num_match.group(1)) + 1)

        used_ids.add(task_id)
        existing_titles.append(block["title"])
        accepted.append(text)
        if max_tasks is not None and len(accepted) >= max_tasks:
            break

    return accepted


def build_dry_run_task(
    objective: str,
    backlog_text: str = "",
    repo_dir: str = ".",
    backlog_path: str = "",
    scope_path: str | None = None,
    discovery_path: str | None = None,
) -> str:
    """Build a deterministic offline preview TASK-XX block grounded in repo files."""
    clean_obj = " ".join(objective.strip().split()) or "Implement vertical slice task"
    task_num = next_task_number(
        backlog_text,
        backlog_path=backlog_path,
        repo_dir=repo_dir,
    )
    files = [
        path for path in scout.list_repo_files(repo_dir=repo_dir, limit=40)
        if not defer.is_blocked_path(
            path,
            scope_path=scope_path,
            discovery_path=discovery_path,
            repo_dir=repo_dir,
        )
    ]

    obj_tokens = scout.normalize_title_tokens(clean_obj)
    matched_files = [
        path for path in files
        if obj_tokens and any(tok in path.lower() for tok in obj_tokens)
    ]
    selected_files = (matched_files or files)[:2]
    files_str = ", ".join(selected_files) if selected_files else "BACKLOG.md"

    title = clean_obj[:80]
    return "\n".join([
        f"- [ ] **TASK-{task_num:02d}: {title}**",
        f"  - **Goal:** {clean_obj}",
        f"  - **Files:** {files_str}",
        "  - **Depends:** none",
        "  - **Traces:** user objective",
        "  - **Criteria:** .amase/test-gate.sh passes with exit code 0",
    ])


def build_dry_run_split_tasks(
    block_text: str,
    backlog_text: str = "",
    repo_dir: str = ".",
    backlog_path: str = "",
) -> list[str]:
    """Build deterministic offline preview sub-tasks when splitting a backlog item."""
    header_match = re.match(r"^- \[ \] \*\*TASK-[0-9A-Z-]+:?\s*(.*?)\*\*", block_text.strip())
    raw_title = header_match.group(1).strip() if header_match else "Failed backlog task"
    base_title = raw_title[:60].strip() or "Failed backlog task"

    files_match = re.search(r"^\s*-\s*\*\*Files:\*\*\s*(.*)$", block_text, flags=re.MULTILINE)
    file_entries = (
        [entry.strip() for entry in files_match.group(1).split(",") if entry.strip()]
        if files_match else []
    )
    if not file_entries:
        file_entries = scout.list_repo_files(repo_dir=repo_dir, limit=2) or ["BACKLOG.md"]

    criteria_match = re.search(r"^\s*-\s*\*\*Criteria:\*\*\s*(.*)$", block_text, flags=re.MULTILINE)
    criteria = criteria_match.group(1).strip() if criteria_match else ""
    if not criteria:
        criteria = ".amase/test-gate.sh passes with exit code 0"

    task_num = next_task_number(
        backlog_text,
        backlog_path=backlog_path,
        repo_dir=repo_dir,
    )
    part1_files = ", ".join(file_entries[:1])
    part2_files = ", ".join(file_entries[1:2] or file_entries[:1])

    return [
        "\n".join([
            f"- [ ] **TASK-{task_num:02d}: {base_title} (Part 1: core)**",
            f"  - **Goal:** Implement core slice for {base_title}.",
            f"  - **Files:** {part1_files}",
            f"  - **Criteria:** {criteria}",
        ]),
        "\n".join([
            f"- [ ] **TASK-{task_num + 1:02d}: {base_title} (Part 2: verify)**",
            f"  - **Goal:** Add focused test verification for {base_title}.",
            f"  - **Files:** {part2_files}",
            f"  - **Criteria:** {criteria}",
        ]),
    ]


def _run_pm_fleet_query(
    user_prompt: str,
    backlog_text: str,
    repo_dir: str = ".",
    task_id: str = "PLANNING",
    title: str = "AMASE: Project Manager",
    status_ok: str = "planned",
    backlog_path: str = "",
    scope_path: str = "",
    discovery_path: str = "",
) -> list[str]:
    """Query the free fleet with the pm persona, record telemetry, and sanitize output."""
    persona_path = os.path.join(ORCHESTRATOR_ROOT, "personas", "pm.md")
    pm_prompt = scout._read_slice(persona_path, max_chars=4000)

    t0 = time.time()
    try:
        content = query_fleet(
            user_prompt,
            system_prompt=pm_prompt,
            model_hint=MODEL,
            title=title,
            role="pm",
        )
        duration = int(time.time() - t0)
        usage = get_last_usage()
        try:
            record_telemetry(
                repo_dir,
                task_id=task_id,
                role="pm",
                model=usage.get("model") or MODEL or "auto",
                duration_seconds=duration,
                tokens_in=usage.get("tokens_in", 0),
                tokens_out=usage.get("tokens_out", 0),
                status=status_ok if content else "empty",
            )
        except Exception:
            pass
        if not content:
            return []
        return sanitize_decomposed_tasks(
            content,
            backlog_text=backlog_text,
            backlog_path=backlog_path,
            repo_dir=repo_dir,
            scope_path=scope_path or None,
            discovery_path=discovery_path or None,
        )
    except Exception as exc:
        sys.stderr.write(f"PM decomposition failed: {exc}\n")
        return []


def decompose_objective(
    objective: str,
    backlog_path: str = "",
    scope_path: str = "",
    status_input: str = "",
    repo_dir: str = ".",
    discovery_path: str = "",
) -> str:
    """Query the free fleet with the pm persona and return sanitized 1-3 task blocks."""
    user_prompt = build_decomposition_prompt(
        objective=objective,
        backlog_path=backlog_path,
        scope_path=scope_path,
        status_input=status_input,
        repo_dir=repo_dir,
        discovery_path=discovery_path,
    )
    backlog_text = scout._read_slice(backlog_path, max_chars=200000)
    tasks = _run_pm_fleet_query(
        user_prompt,
        backlog_text=backlog_text,
        repo_dir=repo_dir,
        task_id="PLANNING",
        title="AMASE: Project Manager",
        status_ok="planned",
        backlog_path=backlog_path,
        scope_path=scope_path,
        discovery_path=discovery_path,
    )
    return "\n\n".join(tasks)


def split_backlog_task(
    backlog_path: str,
    task_id: str,
    scope_path: str = "",
    status_input: str = "",
    repo_dir: str = ".",
    dry_run: bool = False,
    discovery_path: str = "",
) -> tuple[bool, str]:
    """Decompose a pending backlog item into smaller atomic sub-tasks and replace it in-place."""
    ok, msg, span = _find_pending_task_span(backlog_path, task_id, action="split")
    if not ok or span is None:
        return False, msg

    lines = span["lines"]
    backlog_text = "".join(lines)

    if dry_run:
        tasks = build_dry_run_split_tasks(
            span["block_text"],
            backlog_text=backlog_text,
            repo_dir=repo_dir,
            backlog_path=backlog_path,
        )
        return True, "\n\n".join(tasks)

    user_prompt = build_split_prompt(
        task_block=span["block_text"],
        backlog_path=backlog_path,
        scope_path=scope_path,
        status_input=status_input,
        repo_dir=repo_dir,
        discovery_path=discovery_path,
    )
    tasks = _run_pm_fleet_query(
        user_prompt,
        backlog_text=backlog_text,
        repo_dir=repo_dir,
        task_id=span["norm_id"],
        title="AMASE: Project Manager (Split)",
        status_ok="split",
        backlog_path=backlog_path,
        scope_path=scope_path,
        discovery_path=discovery_path,
    )
    if not tasks:
        return False, f"Project Manager failed to split {span['norm_id']} into valid sub-tasks."

    output = "\n\n".join(tasks)
    is_valid, reason = validate_task_blocks(
        output,
        scope_path=scope_path or None,
        discovery_path=discovery_path or None,
        repo_dir=repo_dir,
    )
    if not is_valid:
        return False, f"pre-write validation failed: {reason}"

    had_trailing_blank = (
        span["end"] > span["start"]
        and lines[span["end"] - 1].strip() == ""
    )
    replacement = output + ("\n\n" if had_trailing_blank or span["end"] < len(lines) else "\n")
    with open(backlog_path, "w") as f:
        f.write("".join(lines[:span["start"]]) + replacement + "".join(lines[span["end"]:]))
    _update_last_task_id(backlog_path, output, repo_dir=repo_dir)

    return True, output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="AMASE Project Manager (pm) Requirement Decomposer"
    )
    parser.add_argument("positional_objective", nargs="?", help="User objective to decompose")
    parser.add_argument("--objective", help="User objective or feature request to decompose")
    parser.add_argument("--repo", default=os.getcwd(), help="Target repository directory")
    parser.add_argument("--backlog", default=None, help="Path to BACKLOG.md")
    parser.add_argument("--scope", default=None, help="Path to .amase/scope.md")
    parser.add_argument("--discovery", default=None, help="Path to .amase/discovery.md")
    parser.add_argument("--status", default="", help="Project status summary text or file path")
    parser.add_argument("--append", action="store_true", help="Append decomposed tasks to --backlog")
    parser.add_argument("--remove", metavar="TASK_ID", help="Remove a pending task by TASK_ID from --backlog")
    parser.add_argument("--split", metavar="TASK_ID", help="Split a failed pending task by TASK_ID into smaller atomic sub-tasks")
    parser.add_argument("--dry-run", action="store_true", help="Preview formatted TASK-XX block without LLM call or file writes")
    args = parser.parse_args(argv)

    repo_dir = os.path.abspath(args.repo)
    backlog_path = args.backlog or os.path.join(repo_dir, "BACKLOG.md")
    scope_path = args.scope or os.path.join(repo_dir, ".amase", "scope.md")
    discovery_path = args.discovery or os.path.join(repo_dir, ".amase", "discovery.md")
    objective = (args.objective or args.positional_objective or "").strip()

    if args.remove:
        ok, msg = remove_pending_task(backlog_path, args.remove, dry_run=args.dry_run)
        if not ok:
            sys.stderr.write(f"Error: {msg}\n")
            return 1
        print(msg)
        return 0

    if args.split:
        ok, msg = split_backlog_task(
            backlog_path,
            args.split,
            scope_path=scope_path,
            status_input=args.status,
            repo_dir=repo_dir,
            dry_run=args.dry_run,
            discovery_path=discovery_path,
        )
        if not ok:
            sys.stderr.write(f"Error: {msg}\n")
            return 1
        print(msg)
        return 0

    if not objective and not args.dry_run:
        sys.stderr.write("Error: --objective is required unless --dry-run, --remove, or --split is specified.\n")
        return 2

    if args.dry_run:
        backlog_text = scout._read_slice(backlog_path, max_chars=200000)
        preview = build_dry_run_task(
            objective or "Sample vertical slice task",
            backlog_text=backlog_text,
            repo_dir=repo_dir,
            backlog_path=backlog_path,
            scope_path=scope_path,
            discovery_path=discovery_path,
        )
        print(preview)
        return 0

    output = decompose_objective(
        objective=objective,
        backlog_path=backlog_path,
        scope_path=scope_path,
        status_input=args.status,
        repo_dir=repo_dir,
        discovery_path=discovery_path,
    )
    if not output:
        sys.stderr.write("[-] Project Manager failed to generate valid tasks.\n")
        return 1

    print(output)
    if args.append and backlog_path:
        is_valid, reason = validate_task_blocks(
            output,
            scope_path=scope_path,
            discovery_path=discovery_path,
            repo_dir=repo_dir,
        )
        if not is_valid:
            sys.stderr.write(f"Error: pre-write validation failed: {reason}\n")
            return 1
        with open(backlog_path, "a") as f:
            f.write(f"\n{output}\n")
        _update_last_task_id(backlog_path, output, repo_dir=repo_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
