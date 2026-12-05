#!/usr/bin/env python3
"""
AMASE Defer Manager
Manages DEFER-XX items in .amase/discovery.md and checks blocked paths against
.amase/scope.md and active [DEFERRED] entries in .amase/discovery.md.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import posixpath
import re
import sys
from typing import Any

DEFAULT_DISCOVERY_REL = os.path.join(".amase", "discovery.md")
DEFAULT_SCOPE_REL = os.path.join(".amase", "scope.md")

_DEFAULT_DISCOVERY_HEADER = (
    "# Discovery & Token Optimization Inbox\n\n"
    "Staging area for discovered orchestrator improvements, features, and token-saving ideas.\n\n"
    "---\n\n"
    "## Deferred Items\n"
)

_DEFER_HEADER_RE = re.compile(
    r"^- \[(?P<status>[A-Za-z_ -]+)\]\s+\*\*(?P<id>DEFER-\d+):\s*(?P<title>.+?)\*\*\s*$"
)
_DEFER_ID_ANY_RE = re.compile(r"\bDEFER-(\d+)\b", re.IGNORECASE)
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_RED_ZONE_RE = re.compile(
    r"\b(red\s+zone|strictly\s+forbidden|forbidden|blocked)\b", re.IGNORECASE
)
_INLINE_BLOCKED_RE = re.compile(
    r"^(?:-\s*)?(?:\*\*)?(?:forbidden|blocked)\s*:(?:\*\*)?\s*(.+)$",
    re.IGNORECASE,
)
_BACKTICK_RE = re.compile(r"`([^`]+)`")
_IGNORE_PATH_TOKENS = {"none", "n/a", "na", "-", ""}


def _resolve_file(path: str | None, repo_dir: str, default_rel: str) -> str:
    """Resolve an explicit file path or fall back to <repo_dir>/<default_rel>."""
    if path:
        return path
    return os.path.join(os.path.abspath(repo_dir), default_rel)


def _normalize_path(raw: str) -> str:
    """Normalize a repo-relative path or glob pattern to forward-slash form."""
    cleaned = raw.strip().strip("`'\"").strip()
    if not cleaned:
        return ""
    if cleaned.lower() in _IGNORE_PATH_TOKENS or cleaned.endswith("..."):
        return ""
    trailing_slash = cleaned.endswith("/")
    cleaned = cleaned.replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    cleaned = cleaned.lstrip("/")
    if not cleaned:
        return ""
    norm = posixpath.normpath(cleaned)
    if norm in (".", ""):
        return ""
    if trailing_slash and not norm.endswith("/"):
        norm += "/"
    return norm


def _looks_like_path_token(token: str) -> bool:
    """Return True when a token looks like a file path or glob pattern."""
    norm = _normalize_path(token)
    if not norm:
        return False
    if any(ch in norm for ch in ("/", "*", "?")):
        return True
    if norm.startswith(".") and len(norm) > 1:
        return True
    if "." in norm and not norm.endswith("."):
        return True
    return False


def _split_path_list(raw: str | list[str] | None) -> list[str]:
    """Parse comma-separated or list-form paths into normalized unique tokens."""
    if not raw:
        return []
    items = [raw] if isinstance(raw, str) else list(raw)
    result: list[str] = []
    seen: set[str] = set()
    for item in items:
        for part in str(item).split(","):
            norm = _normalize_path(part)
            if norm and norm not in seen:
                seen.add(norm)
                result.append(norm)
    return result


def _normalize_defer_id(defer_id: str) -> str:
    """Normalize '1', 'defer-1', or 'DEFER-01' into canonical 'DEFER-XX'."""
    raw = defer_id.strip().upper()
    m = re.match(r"^(?:DEFER-)?(\d+)$", raw)
    if not m:
        raise ValueError(f"Invalid DEFER ID: {defer_id}")
    return f"DEFER-{int(m.group(1)):02d}"


def _read_text(path: str) -> str:
    """Read UTF-8 text from path if it exists, else return empty string."""
    if not path or not os.path.isfile(path):
        return ""
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def _parse_defer_blocks(text: str) -> list[dict[str, Any]]:
    """Parse all DEFER-XX item blocks and their line spans from discovery.md text."""
    lines = text.splitlines(keepends=True)
    items: list[dict[str, Any]] = []
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].rstrip("\r\n")
        m = _DEFER_HEADER_RE.match(stripped)
        if not m:
            idx += 1
            continue

        start = idx
        end = idx + 1
        paths: list[str] = []
        reason = ""
        item_status_note = ""

        while end < len(lines):
            sub_raw = lines[end].rstrip("\r\n")
            if sub_raw.strip() == "":
                # Stop at blank line unless followed by another indented sub-bullet
                if end + 1 < len(lines) and lines[end + 1].startswith("  "):
                    end += 1
                    continue
                break
            if not (sub_raw.startswith("  ") or sub_raw.startswith("\t")):
                break

            sub_strip = sub_raw.strip()
            pm = re.match(r"^-\s+\*\*(?:Paths|Files):\*\*\s*(.+)$", sub_strip, re.IGNORECASE)
            if pm:
                paths = _split_path_list(pm.group(1))
            rm = re.match(r"^-\s+\*\*Reason:\*\*\s*(.+)$", sub_strip, re.IGNORECASE)
            if rm:
                reason = rm.group(1).strip()
            sm = re.match(r"^-\s+\*\*Status:\*\*\s*(.+)$", sub_strip, re.IGNORECASE)
            if sm:
                item_status_note = sm.group(1).strip()
            end += 1

        items.append(
            {
                "id": _normalize_defer_id(m.group("id")),
                "title": m.group("title").strip(),
                "status": m.group("status").strip().upper(),
                "paths": paths,
                "reason": reason,
                "status_note": item_status_note,
                "start_line": start,
                "end_line": end,
            }
        )
        idx = end
    return items


def _next_defer_id(text: str) -> str:
    """Return the next sequential DEFER-XX ID based on all IDs in text."""
    max_num = 0
    for m in _DEFER_ID_ANY_RE.finditer(text):
        max_num = max(max_num, int(m.group(1)))
    return f"DEFER-{max_num + 1:02d}"


def add_defer(
    title: str,
    paths: list[str] | str | None = None,
    reason: str = "",
    discovery_path: str | None = None,
    repo_dir: str = ".",
) -> dict[str, Any]:
    """Append a new [DEFERRED] DEFER-XX entry to .amase/discovery.md."""
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Title cannot be empty")

    target_path = _resolve_file(discovery_path, repo_dir, DEFAULT_DISCOVERY_REL)
    existing = _read_text(target_path)
    if not existing.strip():
        existing = _DEFAULT_DISCOVERY_HEADER

    defer_id = _next_defer_id(existing)
    norm_paths = _split_path_list(paths)
    clean_reason = reason.strip()

    block_lines = [f"- [DEFERRED] **{defer_id}: {clean_title}**"]
    if norm_paths:
        formatted_paths = ", ".join(f"`{p}`" for p in norm_paths)
        block_lines.append(f"  - **Paths:** {formatted_paths}")
    if clean_reason:
        block_lines.append(f"  - **Reason:** {clean_reason}")
    block_text = "\n".join(block_lines) + "\n"

    lines = existing.splitlines(keepends=True)
    deferred_heading_idx = None
    for i, line in enumerate(lines):
        hm = _HEADING_RE.match(line.rstrip("\r\n"))
        if hm and "deferred" in hm.group(2).lower():
            deferred_heading_idx = i
            break

    if deferred_heading_idx is not None:
        insert_idx = deferred_heading_idx + 1
        while insert_idx < len(lines):
            if _HEADING_RE.match(lines[insert_idx].rstrip("\r\n")):
                break
            insert_idx += 1
        prefix = "".join(lines[:insert_idx])
        suffix = "".join(lines[insert_idx:])
        if prefix and not prefix.endswith("\n\n"):
            prefix = prefix.rstrip("\n") + "\n\n"
        updated = prefix + block_text + ("\n" + suffix.lstrip("\n") if suffix.strip() else "")
    else:
        base = existing.rstrip("\n") + "\n\n## Deferred Items\n\n"
        updated = base + block_text

    os.makedirs(os.path.dirname(os.path.abspath(target_path)), exist_ok=True)
    with open(target_path, "w", encoding="utf-8") as f:
        f.write(updated)

    return {
        "id": defer_id,
        "title": clean_title,
        "status": "DEFERRED",
        "paths": norm_paths,
        "reason": clean_reason,
    }


def list_defers(
    discovery_path: str | None = None,
    repo_dir: str = ".",
    include_promoted: bool = False,
) -> list[dict[str, Any]]:
    """List DEFER-XX items from .amase/discovery.md."""
    target_path = _resolve_file(discovery_path, repo_dir, DEFAULT_DISCOVERY_REL)
    text = _read_text(target_path)
    items = _parse_defer_blocks(text)
    result: list[dict[str, Any]] = []
    for item in items:
        if not include_promoted and item["status"] != "DEFERRED":
            continue
        result.append(
            {
                "id": item["id"],
                "title": item["title"],
                "status": item["status"],
                "paths": item["paths"],
                "reason": item["reason"],
            }
        )
    return result


def promote_defer(
    defer_id: str,
    discovery_path: str | None = None,
    repo_dir: str = ".",
) -> dict[str, Any]:
    """Promote a [DEFERRED] DEFER-XX item to [PROPOSED] in .amase/discovery.md."""
    canonical_id = _normalize_defer_id(defer_id)
    target_path = _resolve_file(discovery_path, repo_dir, DEFAULT_DISCOVERY_REL)
    text = _read_text(target_path)
    if not text:
        raise ValueError(f"Discovery file not found or empty: {target_path}")

    items = _parse_defer_blocks(text)
    target_item = next((it for it in items if it["id"] == canonical_id), None)
    if target_item is None:
        raise ValueError(f"Deferred item not found: {canonical_id}")
    if target_item["status"] != "DEFERRED":
        raise ValueError(f"{canonical_id} is already {target_item['status']}")

    lines = text.splitlines(keepends=True)
    start = target_item["start_line"]
    end = target_item["end_line"]

    lines[start] = f"- [PROPOSED] **{canonical_id}: {target_item['title']}**\n"

    status_updated = False
    for i in range(start + 1, end):
        if re.match(r"^\s*-\s+\*\*Status:\*\*", lines[i], re.IGNORECASE):
            lines[i] = f"  - **Status:** Promoted from {canonical_id}\n"
            status_updated = True
            break
    if not status_updated:
        lines.insert(end, f"  - **Status:** Promoted from {canonical_id}\n")

    with open(target_path, "w", encoding="utf-8") as f:
        f.write("".join(lines))

    return {
        "id": canonical_id,
        "title": target_item["title"],
        "status": "PROPOSED",
        "paths": target_item["paths"],
        "reason": target_item["reason"],
    }


def _extract_scope_blocked_patterns(scope_text: str) -> list[str]:
    """Extract blocked path/glob patterns from Red Zone sections in scope.md."""
    if not scope_text:
        return []
    patterns: list[str] = []
    seen: set[str] = set()
    in_red_zone = False

    def _add(raw_token: str) -> None:
        if _looks_like_path_token(raw_token):
            norm = _normalize_path(raw_token)
            if norm and norm not in seen:
                seen.add(norm)
                patterns.append(norm)

    for raw_line in scope_text.splitlines():
        line = raw_line.strip()
        hm = _HEADING_RE.match(line)
        if hm:
            in_red_zone = bool(_RED_ZONE_RE.search(hm.group(2)))
            continue

        inline_m = _INLINE_BLOCKED_RE.match(line)
        if inline_m:
            rhs = inline_m.group(1)
            for bt in _BACKTICK_RE.findall(rhs):
                _add(bt)
            rhs_no_bt = _BACKTICK_RE.sub("", rhs)
            for part in rhs_no_bt.split(","):
                _add(part)
            continue

        if in_red_zone:
            for bt in _BACKTICK_RE.findall(line):
                _add(bt)

    return patterns


def extract_blocked_patterns(
    scope_path: str | None = None,
    discovery_path: str | None = None,
    repo_dir: str = ".",
) -> list[str]:
    """Return all blocked path patterns from scope.md and active [DEFERRED] items."""
    resolved_scope = _resolve_file(scope_path, repo_dir, DEFAULT_SCOPE_REL)
    resolved_discovery = _resolve_file(discovery_path, repo_dir, DEFAULT_DISCOVERY_REL)

    patterns = _extract_scope_blocked_patterns(_read_text(resolved_scope))
    seen = set(patterns)

    for item in list_defers(discovery_path=resolved_discovery, repo_dir=repo_dir):
        for pat in item["paths"]:
            if pat not in seen:
                seen.add(pat)
                patterns.append(pat)

    return patterns


def _match_pattern(norm_path: str, pattern: str) -> bool:
    """Return True if normalized path matches a blocked file, directory, or glob pattern."""
    if pattern.endswith("/"):
        prefix = pattern.rstrip("/")
        return norm_path == prefix or norm_path.startswith(prefix + "/")
    if any(ch in pattern for ch in ("*", "?", "[")):
        if "/" in pattern:
            return fnmatch.fnmatch(norm_path, pattern)
        return fnmatch.fnmatch(norm_path, pattern) or fnmatch.fnmatch(
            posixpath.basename(norm_path), pattern
        )
    return norm_path == pattern or norm_path.startswith(pattern + "/")


def is_blocked_path(
    path: str,
    scope_path: str | None = None,
    discovery_path: str | None = None,
    repo_dir: str = ".",
) -> bool:
    """Return True if path matches any Red Zone pattern in scope.md or active [DEFERRED] path."""
    norm = _normalize_path(path)
    if not norm:
        return False
    norm_no_trailing = norm.rstrip("/")
    for pattern in extract_blocked_patterns(
        scope_path=scope_path,
        discovery_path=discovery_path,
        repo_dir=repo_dir,
    ):
        if _match_pattern(norm_no_trailing, pattern):
            return True
    return False


def strip_deferred_sections(discovery_text: str) -> str:
    """Remove [DEFERRED] items and empty Deferred headings from discovery.md text."""
    if not discovery_text:
        return ""
    items = _parse_defer_blocks(discovery_text)
    deferred_ranges = [
        (it["start_line"], it["end_line"]) for it in items if it["status"] == "DEFERRED"
    ]
    if not deferred_ranges:
        return discovery_text

    lines = discovery_text.splitlines(keepends=True)
    skip = [False] * len(lines)
    for start, end in deferred_ranges:
        for i in range(start, end):
            skip[i] = True

    kept = [line for i, line in enumerate(lines) if not skip[i]]

    # Drop any Deferred heading that has no remaining non-blank content before the next heading
    cleaned: list[str] = []
    i = 0
    while i < len(kept):
        hm = _HEADING_RE.match(kept[i].rstrip("\r\n"))
        if hm and "deferred" in hm.group(2).lower():
            j = i + 1
            has_body = False
            while j < len(kept):
                if _HEADING_RE.match(kept[j].rstrip("\r\n")):
                    break
                if kept[j].strip():
                    has_body = True
                    break
                j += 1
            if not has_body:
                i = j
                continue
        cleaned.append(kept[i])
        i += 1

    return "".join(cleaned).rstrip() + ("\n" if any(line.strip() for line in cleaned) else "")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="defer",
        description="Manage DEFER-XX items in .amase/discovery.md and check blocked paths.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Add a DEFER-XX item to .amase/discovery.md")
    p_add.add_argument("title", help="Short title for the deferred item")
    p_add.add_argument(
        "--paths",
        nargs="*",
        default=[],
        help="Paths or globs blocked by this defer item (comma or space separated)",
    )
    p_add.add_argument("--reason", default="", help="Reason for deferring")
    p_add.add_argument("--discovery", default=None, help="Path to discovery.md")
    p_add.add_argument("--repo", default=".", help="Repository root directory")

    p_list = sub.add_parser("list", help="List DEFER-XX items in .amase/discovery.md")
    p_list.add_argument("--all", action="store_true", help="Include promoted items")
    p_list.add_argument("--json", action="store_true", help="Output JSON")
    p_list.add_argument("--discovery", default=None, help="Path to discovery.md")
    p_list.add_argument("--repo", default=".", help="Repository root directory")

    p_promote = sub.add_parser("promote", help="Promote a DEFER-XX item to [PROPOSED]")
    p_promote.add_argument("defer_id", help="DEFER-XX identifier (e.g. DEFER-01)")
    p_promote.add_argument("--discovery", default=None, help="Path to discovery.md")
    p_promote.add_argument("--repo", default=".", help="Repository root directory")

    p_check = sub.add_parser("check", help="Check if a path is blocked by scope or defer items")
    p_check.add_argument("path", help="Path to check")
    p_check.add_argument("--scope", default=None, help="Path to scope.md")
    p_check.add_argument("--discovery", default=None, help="Path to discovery.md")
    p_check.add_argument("--repo", default=".", help="Repository root directory")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "add":
            item = add_defer(
                title=args.title,
                paths=args.paths,
                reason=args.reason,
                discovery_path=args.discovery,
                repo_dir=args.repo,
            )
            paths_str = ", ".join(item["paths"]) if item["paths"] else "none"
            print(f"[+] Added {item['id']}: {item['title']} (paths: {paths_str})")
            return 0

        if args.command == "list":
            items = list_defers(
                discovery_path=args.discovery,
                repo_dir=args.repo,
                include_promoted=args.all,
            )
            if args.json:
                print(json.dumps(items, indent=2))
                return 0
            if not items:
                print("No deferred items.")
                return 0
            for it in items:
                paths_str = ", ".join(it["paths"]) if it["paths"] else "none"
                reason_str = f" — {it['reason']}" if it["reason"] else ""
                print(f"[{it['status']}] {it['id']}: {it['title']} (paths: {paths_str}){reason_str}")
            return 0

        if args.command == "promote":
            item = promote_defer(
                defer_id=args.defer_id,
                discovery_path=args.discovery,
                repo_dir=args.repo,
            )
            print(f"[+] Promoted {item['id']}: {item['title']} -> [{item['status']}]")
            return 0

        if args.command == "check":
            blocked = is_blocked_path(
                path=args.path,
                scope_path=args.scope,
                discovery_path=args.discovery,
                repo_dir=args.repo,
            )
            if blocked:
                print(f"BLOCKED: {args.path}")
                return 1
            print(f"ALLOWED: {args.path}")
            return 0
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
