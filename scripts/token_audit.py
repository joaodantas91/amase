#!/usr/bin/env python3
"""AMASE Prompt Token & Size Audit Engine.

Audits markdown prompt specifications and personas across personas/ and prompts/
to detect context bloat, measure token budgets, and estimate pruning savings.

Usage:
    python3 scripts/token_audit.py --help
    python3 scripts/token_audit.py [--repo <dir>] [--dirs personas,prompts] [--max-bytes 3072] [--strict] [--json]
"""

import argparse
import glob
import importlib.util
import json
import math
import os
import sys
from typing import Dict, List, Any, Optional


DEFAULT_MAX_BYTES = 3072  # 3KB orchestrator boundary invariant
DEFAULT_MAX_TOKENS = 768  # Heuristic token limit (~3KB / 4)

_PRUNE_PROMPT_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "prune-prompt.py"
)


def _load_prune_prompt() -> Any:
    """Load scripts/prune-prompt.py (hyphenated filename requires importlib)."""
    spec = importlib.util.spec_from_file_location("amase_prune_prompt", _PRUNE_PROMPT_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load prune-prompt module from {_PRUNE_PROMPT_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_prune_prompt = _load_prune_prompt()


def estimate_tokens(text: str) -> int:
    """Estimate token count for LLM input (~4 characters per token)."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def prune_content(text: str) -> str:
    """Simulate prompt pruning using prune-prompt.py so <!-- nocompress --> blocks
    are preserved and never counted as pruning savings."""
    return str(_prune_prompt.prune_prompt(text)).strip()


def audit_file(file_path: str, max_bytes: int = DEFAULT_MAX_BYTES, max_tokens: int = DEFAULT_MAX_TOKENS, repo_dir: str = "") -> Dict[str, Any]:
    """Audit a single prompt or persona file."""
    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()

    byte_size = len(content.encode("utf-8"))
    token_count = estimate_tokens(content)
    line_count = len(content.splitlines())
    word_count = len(content.split())

    pruned = prune_content(content)
    pruned_bytes = len(pruned.encode("utf-8"))
    pruned_tokens = estimate_tokens(pruned)
    savings_bytes = max(0, byte_size - pruned_bytes)
    savings_tokens = max(0, token_count - pruned_tokens)

    bloated = False
    reasons = []
    if byte_size > max_bytes:
        bloated = True
        reasons.append(f"size {byte_size}B > {max_bytes}B ({byte_size - max_bytes}B over)")
    if token_count > max_tokens:
        bloated = True
        reasons.append(f"tokens ~{token_count} > {max_tokens} (~{token_count - max_tokens} over)")

    rel_path = os.path.relpath(file_path, repo_dir) if repo_dir else file_path

    return {
        "path": rel_path,
        "abs_path": os.path.abspath(file_path),
        "bytes": byte_size,
        "tokens": token_count,
        "lines": line_count,
        "words": word_count,
        "pruned_bytes": pruned_bytes,
        "pruned_tokens": pruned_tokens,
        "savings_bytes": savings_bytes,
        "savings_tokens": savings_tokens,
        "bloated": bloated,
        "reason": "; ".join(reasons) if reasons else "OK",
        "status": "BLOAT" if bloated else "OK",
    }


def find_target_files(repo_dir: str, dirs: List[str], explicit_files: Optional[List[str]] = None) -> List[str]:
    """Find markdown files in target prompt and persona directories."""
    if explicit_files:
        files = []
        for ef in explicit_files:
            p = os.path.abspath(ef) if os.path.isabs(ef) else os.path.join(repo_dir, ef)
            if os.path.isfile(p):
                files.append(p)
        return sorted(list(set(files)))

    matched_files = []
    for d in dirs:
        dir_path = os.path.join(repo_dir, d.strip())
        if os.path.isdir(dir_path):
            for ext in ("*.md", "*.txt"):
                matched_files.extend(glob.glob(os.path.join(dir_path, ext)))
                matched_files.extend(glob.glob(os.path.join(dir_path, "**", ext), recursive=True))

    return sorted(list(set(matched_files)))


def run_token_audit(
    repo_dir: str = ".",
    dirs: Optional[List[str]] = None,
    explicit_files: Optional[List[str]] = None,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> Dict[str, Any]:
    """Run token audit across configured directories/files."""
    target_dirs = dirs or ["personas", "prompts"]
    files = find_target_files(repo_dir, target_dirs, explicit_files)

    audit_results = [audit_file(f, max_bytes=max_bytes, max_tokens=max_tokens, repo_dir=repo_dir) for f in files]

    total_bytes = sum(r["bytes"] for r in audit_results)
    total_tokens = sum(r["tokens"] for r in audit_results)
    total_savings_bytes = sum(r["savings_bytes"] for r in audit_results)
    total_savings_tokens = sum(r["savings_tokens"] for r in audit_results)
    bloated_files = [r for r in audit_results if r["bloated"]]

    passed = len(bloated_files) == 0

    return {
        "files": audit_results,
        "total_files": len(audit_results),
        "total_bytes": total_bytes,
        "total_tokens": total_tokens,
        "total_savings_bytes": total_savings_bytes,
        "total_savings_tokens": total_savings_tokens,
        "bloated_count": len(bloated_files),
        "max_bytes_threshold": max_bytes,
        "max_tokens_threshold": max_tokens,
        "passed": passed,
    }


def format_table(results: Dict[str, Any]) -> str:
    """Format audit results as a readable ASCII report table."""
    lines = []
    border = "=" * 80
    sub_border = "-" * 80

    lines.append(border)
    lines.append("AMASE Prompt Token & Size Audit Report")
    lines.append(border)
    lines.append(f"{'Target File':<36} {'Bytes':>8} {'Tokens':>8} {'Lines':>6} {'Status':>8} {'Prune Sav.':>9}")
    lines.append(sub_border)

    for item in results["files"]:
        status_str = item["status"]
        sav_str = f"-{item['savings_tokens']}T" if item["savings_tokens"] > 0 else "0T"
        path_display = item["path"]
        if len(path_display) > 35:
            path_display = "..." + path_display[-32:]
        lines.append(
            f"{path_display:<36} {item['bytes']:>7}B {item['tokens']:>7}T {item['lines']:>6} {status_str:>8} {sav_str:>9}"
        )

    lines.append(sub_border)
    tot_kb = results["total_bytes"] / 1024.0
    sav_kb = results["total_savings_bytes"] / 1024.0
    summary = (
        f"Total: {results['total_files']} files | {tot_kb:.1f} KB | "
        f"~{results['total_tokens']} tokens | {results['bloated_count']} bloated | "
        f"Prune savings: {sav_kb:.1f} KB (~{results['total_savings_tokens']} tokens)"
    )
    lines.append(summary)
    lines.append(border)
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="AMASE Prompt Token Audit Engine - Detect prompt bloat across personas and prompts"
    )
    parser.add_argument("--repo", default=".", help="Path to repository root")
    parser.add_argument("--dirs", default="personas,prompts", help="Comma-separated directories to audit (default: personas,prompts)")
    parser.add_argument("--files", nargs="*", default=None, help="Specific file paths to audit")
    parser.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES, help=f"Max allowed bytes per file (default: {DEFAULT_MAX_BYTES})")
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS, help=f"Max allowed tokens per file (default: {DEFAULT_MAX_TOKENS})")
    parser.add_argument("--strict", action="store_true", help="Exit with non-zero code if any file exceeds threshold")
    parser.add_argument("--json", action="store_true", help="Output results in JSON format")

    args = parser.parse_args()

    repo_dir = os.path.abspath(args.repo)
    dirs = [d.strip() for d in args.dirs.split(",") if d.strip()]

    results = run_token_audit(
        repo_dir=repo_dir,
        dirs=dirs,
        explicit_files=args.files,
        max_bytes=args.max_bytes,
        max_tokens=args.max_tokens,
    )

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print(format_table(results))

    if args.strict and not results["passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
