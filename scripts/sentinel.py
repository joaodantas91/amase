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
import json
import time
import subprocess
import urllib.request

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ORCHESTRATOR_ROOT = os.path.dirname(SCRIPTS_DIR)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)
from fleet import query_fleet, get_last_usage
from telemetry import record as record_telemetry

MODEL = os.getenv("SENTINEL_MODEL", "sentinel-fleet")

AUDIT_PATH = os.path.join(ORCHESTRATOR_ROOT, "AUDIT.md")
BACKLOG_PATH = os.path.join(ORCHESTRATOR_ROOT, "BACKLOG.md")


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


def _write_audit_table(result: str) -> None:
    severity_match = re.search(r'^- \[(CRITICAL|HIGH|MEDIUM|LOW|INFO)\]', result, re.MULTILINE)
    severity = severity_match.group(1) if severity_match else "INFO"
    table = (
        "| Severity | Description |\n"
        "|----------|-------------|\n"
        f"| [*{severity}*] | {result.strip()} |\n"
    )
    with open(AUDIT_PATH, "w", encoding="utf-8") as f:
        f.write("**AUDIT.md**\n")
        f.write("```markdown\n")
        f.write(table)
        f.write("```\n")
        f.write("---\n")


def _route_sec_items(result: str) -> None:
    sec_items = re.findall(r'TASK-SEC-\d+', result)
    if sec_items:
        existing = ""
        try:
            with open(BACKLOG_PATH, "r", encoding="utf-8") as f:
                existing = f.read()
        except FileNotFoundError:
            existing = ""
        appended = False
        for item in sec_items:
            if item not in existing:
                with open(BACKLOG_PATH, "a", encoding="utf-8") as f:
                    f.write(f"- [ ] {item}\n")
                appended = True


def run_audit(target_dir, base_ref="HEAD~1"):
    try:
        result = subprocess.run(
            ["git", "-C", target_dir, "diff", base_ref],
            capture_output=True, text=True, timeout=30
        )
        diff = result.stdout if result.returncode == 0 else ""
    except Exception:
        diff = ""

    with open(os.path.join(ORCHESTRATOR_ROOT, "personas", "sentinel.md"), "r") as f:
        sentinel_prompt = f.read()

    user_prompt = build_audit_prompt(diff)

    t0 = time.time()
    try:
        result = query_fleet(user_prompt, system_prompt=sentinel_prompt, model_hint=MODEL, title="AMASE: Sentinel")
        duration = int(time.time() - t0)
        usage = get_last_usage()
        try:
            record_telemetry(
                target_dir,
                task_id="AUDIT",
                role="sentinel",
                model=usage.get("model") or MODEL,
                duration_seconds=duration,
                tokens_in=usage.get("tokens_in", 0),
                tokens_out=usage.get("tokens_out", 0),
                status="clean" if "Core invariants verified clean" in (result or "") else "flagged"
            )
        except Exception:
            pass
        _write_audit_table(result or "")
        _route_sec_items(result or "")
        if result:
            print(result)
            return result
        return None
    except Exception as e:
        print(f"[-] Sentinel audit failed: {e}", file=sys.stderr)
        return None


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="AMASE Sentinel Persona Runner")
    parser.add_argument("positional_target", nargs="?", default=None, help="Target repository directory")
    parser.add_argument("--repo", dest="repo", default=None, help="Target repository directory")
    parser.add_argument("--base", dest="base", default="HEAD~1", help="Base git ref for diff")
    parser.add_argument("--dry-run", action="store_true", help="Print prompt only without executing LLM")

    args, _ = parser.parse_known_args()
    target = os.path.abspath(args.repo or args.positional_target or ".")
    base = args.base

    if args.dry_run:
        try:
            result = subprocess.run(
                ["git", "-C", target, "diff", base],
                capture_output=True, text=True, timeout=30
            )
            diff = result.stdout if result.returncode == 0 else ""
        except Exception:
            diff = ""
        user_prompt = build_audit_prompt(diff)
        print(user_prompt)
        sys.exit(0)

    run_audit(target, base)
