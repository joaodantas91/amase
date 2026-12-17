#!/usr/bin/env python3
"""
Sentinel Persona Runner
Audits recent git commits/diffs for security vulnerabilities, injection risks,
permission escalation, resource leaks, and code duplication (PONYTAIL Rung 2 violations).
Outputs report to AUDIT.md.
"""
import os
import re
import sys
import time
import subprocess
from typing import Any, Dict, List, Optional

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ORCHESTRATOR_ROOT = os.path.dirname(SCRIPTS_DIR)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
from fleet import query_fleet, get_last_usage
from telemetry import record as record_telemetry

MODEL = os.getenv("SENTINEL_MODEL", "")

AUDIT_PATH = os.path.join(ORCHESTRATOR_ROOT, "AUDIT.md")
BACKLOG_PATH = os.path.join(ORCHESTRATOR_ROOT, "BACKLOG.md")

MAX_FINDINGS = 8
CLEAN_MESSAGE = "Core invariants verified clean"
SEVERITY_ORDER: Dict[str, int] = {
    "CRITICAL": 0,
    "HIGH": 1,
    "MEDIUM": 2,
    "LOW": 3,
    "INFO": 4,
}
_FINDING_LINE_RE = re.compile(
    r"^(?:[-*]\s*)?\[(CRITICAL|HIGH|MEDIUM|LOW|INFO)\]\s*(.+)$"
)
_URL_RE = re.compile(r"https?://\S+")
_FILE_LINE_RE = re.compile(
    r"`?([A-Za-z0-9_./-]*[A-Za-z_][A-Za-z0-9_./-]*):(\d+)(?:-\d+)?`?"
)
_CONFIDENCE_RE = re.compile(
    r"\bConfidence\b\s*[:=]\s*`?(HIGH|MEDIUM|LOW)`?", re.IGNORECASE
)


def build_audit_prompt(diff: str) -> str:
    return f"""You are Sentinel. Audit this recent git diff for:
1. Security & injection risks (command/SQL/template injection, unsafe deserialization, path traversal)
2. Prototype pollution, unsafe overrides, or insecure object manipulation
3. Permission escalation, broad network/file access scopes, or credential exposure
4. Code duplication (PONYTAIL Rung 2): Are new helpers reinventing utilities that already exist in shared modules?
5. Missing input/schema validation, sanitization guards, or unhandled error boundaries

DIFF TO AUDIT:
{diff[:4000]}

Format your response following the AUDIT.md contract:
- [CRITICAL] / [HIGH] / [MEDIUM] / [LOW] / [INFO]
If clean, report 'Core invariants verified clean'.
"""


def parse_finding_line(line: str) -> Optional[Dict[str, Any]]:
    """Parse a single finding line, requiring valid file:line grounding."""
    stripped = line.strip()
    if not stripped:
        return None
    match = _FINDING_LINE_RE.match(stripped)
    if not match:
        return None

    severity = match.group(1).upper()
    body = match.group(2)

    body_no_urls = _URL_RE.sub("", body)
    file_match = _FILE_LINE_RE.search(body_no_urls)
    if not file_match or int(file_match.group(2)) <= 0:
        return None

    file_line = f"{file_match.group(1)}:{file_match.group(2)}"
    conf_match = _CONFIDENCE_RE.search(body)
    confidence = conf_match.group(1).upper() if conf_match else "LOW"
    normalized_raw = stripped if stripped.startswith(("-", "*")) else f"- {stripped}"

    return {
        "raw": normalized_raw,
        "severity": severity,
        "file_line": file_line,
        "confidence": confidence,
    }


def process_findings(
    raw_output: str, max_findings: int = MAX_FINDINGS
) -> List[Dict[str, Any]]:
    """Filter ungrounded claims, deduplicate by (file:line, severity), sort, and cap."""
    if not raw_output:
        return []

    deduped: List[Dict[str, Any]] = []
    seen = set()
    for line in raw_output.splitlines():
        parsed = parse_finding_line(line)
        if not parsed:
            continue
        key = (parsed["file_line"].lower(), parsed["severity"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(parsed)

    deduped.sort(key=lambda f: SEVERITY_ORDER.get(f["severity"], 99))
    return deduped[:max_findings]


def _write_audit_table(result: str) -> None:
    severity_match = re.search(
        r"^- \[(CRITICAL|HIGH|MEDIUM|LOW|INFO)\]", result, re.MULTILINE
    )
    severity = severity_match.group(1) if severity_match else "INFO"
    description = result.strip().replace("\n", "<br>")
    table = (
        "| Severity | Description |\n"
        "|----------|-------------|\n"
        f"| [*{severity}*] | {description} |\n"
    )
    with open(AUDIT_PATH, "w", encoding="utf-8") as f:
        f.write("**AUDIT.md**\n")
        f.write("```markdown\n")
        f.write(table)
        f.write("```\n")
        f.write("---\n")


def _route_sec_items(findings: List[Dict[str, Any]]) -> List[str]:
    """Queue TASK-SEC-* items to BACKLOG.md only for HIGH-confidence findings."""
    sec_items: List[str] = []
    for finding in findings:
        if finding.get("confidence", "").upper() != "HIGH":
            continue
        for item in re.findall(r"TASK-SEC-\d+", finding.get("raw", "")):
            if item not in sec_items:
                sec_items.append(item)

    if not sec_items:
        return []

    try:
        with open(BACKLOG_PATH, "r", encoding="utf-8") as f:
            existing = f.read()
    except FileNotFoundError:
        existing = ""

    appended: List[str] = []
    for item in sec_items:
        if item not in existing:
            with open(BACKLOG_PATH, "a", encoding="utf-8") as f:
                f.write(f"- [ ] {item}\n")
            existing += f"- [ ] {item}\n"
            appended.append(item)
    return appended


def run_audit(
    target_dir: str, base_ref: str = "HEAD~1", apply: bool = False
) -> Optional[str]:
    try:
        diff_proc = subprocess.run(
            ["git", "-C", target_dir, "diff", base_ref],
            capture_output=True,
            text=True,
            timeout=30,
        )
        diff = diff_proc.stdout if diff_proc.returncode == 0 else ""
    except Exception:
        diff = ""

    with open(os.path.join(ORCHESTRATOR_ROOT, "personas", "sentinel.md"), "r") as f:
        sentinel_prompt = f.read()

    user_prompt = build_audit_prompt(diff)

    t0 = time.time()
    try:
        raw_result = query_fleet(
            user_prompt,
            system_prompt=sentinel_prompt,
            model_hint=MODEL,
            title="AMASE: Sentinel",
            role="sentinel",
        )
        duration = int(time.time() - t0)
        usage = get_last_usage()

        if not raw_result:
            return None

        findings = process_findings(raw_result)
        output = "\n".join(f["raw"] for f in findings) if findings else CLEAN_MESSAGE
        status = "flagged" if findings else "clean"

        try:
            record_telemetry(
                target_dir,
                task_id="AUDIT",
                role="sentinel",
                model=usage.get("model") or MODEL or "auto",
                duration_seconds=duration,
                tokens_in=usage.get("tokens_in", 0),
                tokens_out=usage.get("tokens_out", 0),
                status=status,
            )
        except Exception:
            pass

        if apply:
            _write_audit_table(output)
            _route_sec_items(findings)

        print(output)
        return output
    except Exception as e:
        print(f"[-] Sentinel audit failed: {e}", file=sys.stderr)
        return None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="AMASE Sentinel Persona Runner")
    parser.add_argument(
        "positional_target", nargs="?", default=None, help="Target repository directory"
    )
    parser.add_argument(
        "--repo", dest="repo", default=None, help="Target repository directory"
    )
    parser.add_argument(
        "--base", dest="base", default="HEAD~1", help="Base git ref for diff"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print prompt only without executing LLM",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write AUDIT.md and queue HIGH-confidence TASK-SEC items to BACKLOG.md",
    )

    args, _ = parser.parse_known_args()
    target = os.path.abspath(args.repo or args.positional_target or ".")
    base = args.base

    if args.dry_run:
        try:
            result = subprocess.run(
                ["git", "-C", target, "diff", base],
                capture_output=True,
                text=True,
                timeout=30,
            )
            diff = result.stdout if result.returncode == 0 else ""
        except Exception:
            diff = ""
        user_prompt = build_audit_prompt(diff)
        print(user_prompt)
        sys.exit(0)

    run_audit(target, base, apply=args.apply)
