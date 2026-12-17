#!/usr/bin/env python3
"""
AMASE Reviewer Persona Runner
Audits repository files and git diffs against personas/reviewer.md gates
for invariant drift, code smells, bugs, trivial tests, and type hygiene.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ORCHESTRATOR_ROOT = os.path.dirname(SCRIPTS_DIR)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from fleet import get_last_usage, query_fleet
import scout
from telemetry import record as record_telemetry

MODEL = os.getenv("REVIEWER_MODEL", "")
DEFAULT_PERSONA_PATH = os.path.join(ORCHESTRATOR_ROOT, "personas", "reviewer.md")

MAX_DIFF_CHARS = 4000
MAX_FILES_CHARS = 4000
MAX_FINDINGS = 8

_REJECTED_STRUCTURED_RE = re.compile(
    r"^(?:[-*]\s*)?REJECTED:\s*\[(P[0-3])\|(HIGH|MEDIUM|LOW)\]\s*(.+?)\s+at\s+"
    r"`?([A-Za-z0-9_./-]*[A-Za-z_][A-Za-z0-9_./-]*:\d+(?:-\d+)?)`?\s*$",
    re.IGNORECASE,
)
_REJECTED_GENERIC_RE = re.compile(r"^(?:[-*]\s*)?REJECTED:\s*(.+)$", re.IGNORECASE)
_APPROVED_RE = re.compile(r"^(?:[-*]\s*)?APPROVED:\s*(.*)$", re.IGNORECASE)
_PRIORITY_ORDER: Dict[str, int] = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}


def load_reviewer_persona(persona_path: Optional[str] = None) -> str:
    """Load personas/reviewer.md content with a concise fallback."""
    target = persona_path or DEFAULT_PERSONA_PATH
    content = scout._read_slice(target, max_chars=4000)
    if content:
        return content
    return (
        "You are Senior Reviewer. Audit diffs and files for code smells, bugs, "
        "trivial tests, and strict type hygiene. Output APPROVED: <summary> or "
        "REJECTED: [<P0-P3>|<HIGH|MEDIUM|LOW>] <rule violated> at file:line."
    )


def collect_diff(target_dir: str, base_ref: str = "HEAD~1") -> str:
    """Collect git diff against base_ref in target_dir; return empty string on failure."""
    try:
        proc = subprocess.run(
            ["git", "-C", target_dir, "diff", base_ref],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return proc.stdout if proc.returncode == 0 else ""
    except Exception:
        return ""


def collect_file_snippets(
    target_dir: str, files: List[str], max_chars_per_file: int = 1500
) -> str:
    """Safely read bounded slices of target files inside target_dir."""
    root = os.path.realpath(target_dir)
    chunks: List[str] = []
    total_chars = 0

    for rel_path in files:
        if not rel_path:
            continue
        candidate = os.path.realpath(os.path.join(root, rel_path))
        if candidate != root and not candidate.startswith(root + os.sep):
            continue
        if not os.path.isfile(candidate):
            continue

        snippet = scout._read_slice(candidate, max_chars=max_chars_per_file)
        if not snippet:
            continue
        display_path = os.path.relpath(candidate, root)
        block = f"### FILE: {display_path}\n{snippet}"
        if total_chars + len(block) > MAX_FILES_CHARS and chunks:
            break
        chunks.append(block)
        total_chars += len(block)

    return "\n\n".join(chunks)[:MAX_FILES_CHARS]


def build_review_prompt(diff: str = "", files_context: str = "") -> str:
    """Build compact review prompt aligned with personas/reviewer.md gates."""
    diff_section = diff[:MAX_DIFF_CHARS].strip() or "(empty diff)"
    files_section = files_context[:MAX_FILES_CHARS].strip()

    prompt = (
        "You are Senior Reviewer. Audit the changes below against these gates:\n"
        "1. Design Token Compliance (when UI tokens exist, zero hardcoded hex colors)\n"
        "2. Zero Trivial / Cosmetic Tests (tests must verify real behavior)\n"
        "3. Ergonomics & Accessibility (labels, contrast, no emoji icons)\n"
        "4. Code & Strict Language Type Hygiene (no unchecked casts, Ponytail/YAGNI, no duplication, no bugs)\n\n"
        f"DIFF TO REVIEW:\n{diff_section}\n"
    )
    if files_section:
        prompt += f"\nTARGET FILES:\n{files_section}\n"

    prompt += (
        "\nOUTPUT CONTRACT:\n"
        f"- If violations exist, output at most {MAX_FINDINGS} terse one-line findings:\n"
        "  REJECTED: [<P0-P3>|<HIGH|MEDIUM|LOW>] <rule violated> at file:line\n"
        "- If clean, output:\n"
        "  APPROVED: <concise summary>\n"
    )
    return prompt


def parse_review_verdict(
    raw_output: str, max_findings: int = MAX_FINDINGS
) -> Dict[str, Any]:
    """Parse structured APPROVED/REJECTED reviewer output into a verdict dict."""
    if not raw_output or not raw_output.strip():
        return {
            "approved": False,
            "status": "rejected",
            "summary": "Empty reviewer output",
            "violations": [],
            "raw": "",
        }

    violations: List[Dict[str, str]] = []
    seen = set()
    generic_rejections: List[str] = []
    approved_summary = ""

    for line in raw_output.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        struct_match = _REJECTED_STRUCTURED_RE.match(stripped)
        if struct_match:
            priority = struct_match.group(1).upper()
            confidence = struct_match.group(2).upper()
            rule = " ".join(struct_match.group(3).split())
            file_line = struct_match.group(4).strip()
            line_num = int(file_line.split(":")[1].split("-")[0])
            if line_num <= 0:
                continue
            key = (file_line.lower(), priority, rule.lower())
            if key in seen:
                continue
            seen.add(key)
            violations.append(
                {
                    "priority": priority,
                    "confidence": confidence,
                    "rule": rule,
                    "file_line": file_line,
                    "raw": f"REJECTED: [{priority}|{confidence}] {rule} at {file_line}",
                }
            )
            continue

        generic_match = _REJECTED_GENERIC_RE.match(stripped)
        if generic_match:
            generic_rejections.append(generic_match.group(1).strip())
            continue

        approved_match = _APPROVED_RE.match(stripped)
        if approved_match and not approved_summary:
            approved_summary = approved_match.group(1).strip() or "Clean"

    violations.sort(key=lambda v: _PRIORITY_ORDER.get(v["priority"], 99))
    if max_findings >= 0:
        violations = violations[:max_findings]

    if violations or generic_rejections:
        summary = (
            violations[0]["raw"]
            if violations
            else f"REJECTED: {generic_rejections[0]}"
        )
        return {
            "approved": False,
            "status": "rejected",
            "summary": summary,
            "violations": violations,
            "raw": raw_output.strip(),
        }

    if approved_summary:
        return {
            "approved": True,
            "status": "approved",
            "summary": approved_summary,
            "violations": [],
            "raw": raw_output.strip(),
        }

    return {
        "approved": False,
        "status": "rejected",
        "summary": "Unrecognized reviewer output format",
        "violations": [],
        "raw": raw_output.strip(),
    }


def run_review(
    target_dir: str,
    base_ref: str = "HEAD~1",
    files: Optional[List[str]] = None,
    dry_run: bool = False,
    model: str = "",
) -> Dict[str, Any]:
    """Execute code/diff review and return structured verdict dict."""
    resolved_dir = os.path.abspath(target_dir)
    diff = collect_diff(resolved_dir, base_ref=base_ref)
    target_files = list(files) if files else []
    if not diff and not target_files:
        target_files = scout.list_repo_files(resolved_dir, limit=10)
    files_context = collect_file_snippets(resolved_dir, target_files) if target_files else ""

    user_prompt = build_review_prompt(diff=diff, files_context=files_context)
    if dry_run:
        return {
            "approved": True,
            "status": "dry-run",
            "summary": "Dry-run prompt generated",
            "violations": [],
            "prompt": user_prompt,
            "raw": user_prompt,
        }

    persona_prompt = load_reviewer_persona()
    selected_model = model or MODEL
    t0 = time.time()

    try:
        raw_result = query_fleet(
            user_prompt,
            system_prompt=persona_prompt,
            model_hint=selected_model,
            title="AMASE: Reviewer",
            role="reviewer",
        )
        duration = int(time.time() - t0)
        usage = get_last_usage()
        verdict = parse_review_verdict(raw_result)

        try:
            record_telemetry(
                resolved_dir,
                task_id="REVIEW",
                role="reviewer",
                model=usage.get("model") or selected_model or "auto",
                duration_seconds=duration,
                tokens_in=usage.get("tokens_in", 0),
                tokens_out=usage.get("tokens_out", 0),
                status=verdict["status"],
            )
        except Exception:
            pass

        return verdict
    except Exception as exc:
        return {
            "approved": False,
            "status": "error",
            "summary": f"Reviewer execution failed: {exc}",
            "violations": [],
            "raw": "",
        }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="AMASE Reviewer Persona Runner")
    parser.add_argument(
        "positional_target",
        nargs="?",
        default=None,
        help="Target repository directory",
    )
    parser.add_argument(
        "--repo",
        "-r",
        dest="repo",
        default=None,
        help="Target repository directory",
    )
    parser.add_argument(
        "--base",
        default="HEAD~1",
        help="Base git ref for diff (default: HEAD~1)",
    )
    parser.add_argument(
        "--files",
        nargs="*",
        default=None,
        help="Optional list of repository-relative files to inspect",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print review prompt without querying LLM fleet",
    )
    parser.add_argument(
        "--model",
        default="",
        help="Override LLM model hint",
    )
    parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Emit structured JSON verdict",
    )

    args = parser.parse_args(argv)
    target = os.path.abspath(args.repo or args.positional_target or ".")

    verdict = run_review(
        target_dir=target,
        base_ref=args.base,
        files=args.files,
        dry_run=args.dry_run,
        model=args.model,
    )

    if args.dry_run:
        print(verdict["prompt"])
        return 0

    if args.json_output:
        print(json.dumps(verdict, separators=(",", ":")))
    elif verdict["approved"]:
        print(f"APPROVED: {verdict['summary']}")
    elif verdict["violations"]:
        for v in verdict["violations"]:
            print(v["raw"])
    else:
        print(f"REJECTED: {verdict['summary']}", file=sys.stderr)

    return 0 if verdict["approved"] else 1


if __name__ == "__main__":
    sys.exit(main())
