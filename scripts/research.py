#!/usr/bin/env python3
"""
AMASE Researcher Persona Runner
Performs read-only investigation of repository architecture, dependency manifests,
and existing modules before task decomposition or planning.
Synthesizes a dense, actionable research brief (<2KB).
"""
import argparse
import os
import sys
import time

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ORCHESTRATOR_ROOT = os.path.dirname(SCRIPTS_DIR)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from fleet import get_last_usage, query_fleet
import scout
from telemetry import record as record_telemetry

MODEL = os.getenv("RESEARCHER_MODEL", "")

MANIFEST_FILES = [
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "Cargo.toml",
    "go.mod",
    "Gemfile",
    "pom.xml",
    "build.gradle",
    "composer.json",
    "mix.exs",
]


def find_dependency_manifests(repo_dir: str) -> list[str]:
    """Identify present dependency and package manifests in repository root."""
    found = []
    for manifest in MANIFEST_FILES:
        target = os.path.join(repo_dir, manifest)
        if os.path.isfile(target):
            found.append(manifest)
    return found


def collect_research_context(repo_dir: str, query: str = "") -> dict:
    """Gather read-only codebase signals (files, manifests, scope boundaries)."""
    tracked_files = scout.list_repo_files(repo_dir, limit=35)
    manifests = find_dependency_manifests(repo_dir)

    scope_path = os.path.join(repo_dir, ".amase", "scope.md")
    scope_content = scout._read_slice(scope_path, max_chars=1200)

    recent_commits = scout.get_recent_commits(repo_dir, limit=5)

    return {
        "repo_dir": repo_dir,
        "query": query,
        "tracked_files": tracked_files,
        "manifests": manifests,
        "scope": scope_content,
        "recent_commits": recent_commits,
    }


def build_dry_run_brief(query: str, repo_dir: str, context: dict) -> str:
    """Format structured markdown brief conforming to personas/researcher.md under 2KB."""
    topic = query.strip() or "Repository Architecture & Constraints"
    tracked = context.get("tracked_files", [])
    manifests = context.get("manifests", [])
    scope = context.get("scope", "")

    file_entries = [f"- `{f}`: Tracked module / project file" for f in tracked[:10]]
    if not file_entries:
        file_entries = ["- `(No tracked files detected in target path)`"]

    manifest_entries = [f"- Detected package manifest: `{m}`" for m in manifests]
    if not manifest_entries:
        manifest_entries = ["- Standard library and local scripts (no external manifests detected)"]

    if scope:
        first_scope_line = scope.strip().splitlines()[0]
        manifest_entries.append(f"- Scope boundary: {first_scope_line}")

    brief = f"""# Research Brief: {topic}

## Architectural Overview & Key Files
{chr(10).join(file_entries)}

## Dependency Manifests & Constraints
{chr(10).join(manifest_entries)}

## Implementation Findings & Reusable Components
- Prioritize standard library first; zero new runtime dependencies without hard justification.
- Verified {len(tracked)} tracked repository files for contextual grounding.

## Recommendations for Task Decomposition (PM / Scout)
- Formulate atomic vertical slice tasks targeting identified paths with deterministic test criteria.
- Keep execution bounded within isolated child worktree.
"""
    return brief.strip()[:2048]


def build_research_prompt(context: dict, query: str) -> str:
    """Build compact LLM prompt for researcher persona."""
    tracked = ", ".join(context.get("tracked_files", [])[:25])
    manifests = ", ".join(context.get("manifests", [])) or "None"
    scope = context.get("scope", "")[:800]
    topic = query.strip() or "Repository Architecture"

    return f"""INVESTIGATION OBJECTIVE: {topic}

CODEBASE SIGNALS:
- Tracked Files: {tracked}
- Manifests: {manifests}
- Scope Boundaries:
{scope}

Generate a concise research brief strictly in markdown under 2KB according to your persona contract.
"""


def run_research(
    repo_dir: str,
    query: str,
    dry_run: bool = False,
    model: str = "",
) -> str:
    """Execute researcher investigation and return markdown brief."""
    repo_dir = os.path.abspath(repo_dir)
    context = collect_research_context(repo_dir, query=query)

    if dry_run:
        return build_dry_run_brief(query, repo_dir, context)

    researcher_prompt_path = os.path.join(ORCHESTRATOR_ROOT, "personas", "researcher.md")
    system_prompt = scout._read_slice(researcher_prompt_path, max_chars=4000)
    if not system_prompt:
        system_prompt = (
            "You are Researcher, a read-only codebase investigator. "
            "Synthesize a dense, actionable research brief under 2KB."
        )

    user_prompt = build_research_prompt(context, query)
    selected_model = model or MODEL

    t0 = time.time()
    try:
        result = query_fleet(
            user_prompt,
            system_prompt=system_prompt,
            model_hint=selected_model,
            title="AMASE: Researcher",
            role="researcher",
        )
        duration = int(time.time() - t0)
        usage = get_last_usage()
        try:
            record_telemetry(
                repo_dir,
                task_id="RESEARCH",
                role="researcher",
                model=usage.get("model") or selected_model or "auto",
                duration_seconds=duration,
                tokens_in=usage.get("tokens_in", 0),
                tokens_out=usage.get("tokens_out", 0),
                status="researched",
            )
        except Exception:
            pass
        if result and result.strip():
            return result.strip()[:2048]
    except Exception:
        pass

    # Graceful fallback to deterministic brief if fleet unavailable
    return build_dry_run_brief(query, repo_dir, context)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="AMASE Researcher: Read-Only Codebase & Dependency Investigator"
    )
    parser.add_argument(
        "positional_query",
        nargs="*",
        help="Target topic, feature, or question to investigate",
    )
    parser.add_argument(
        "--query",
        "-q",
        default="",
        help="Target topic, feature, or question to investigate",
    )
    parser.add_argument(
        "--repo",
        "-r",
        default=".",
        help="Target repository directory (default: current directory)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Synthesize brief without querying LLM fleet",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="",
        help="Optional path to write markdown brief",
    )
    parser.add_argument(
        "--model",
        default="",
        help="Override LLM model name",
    )

    args = parser.parse_args(argv)

    query_parts = []
    if args.query:
        query_parts.append(args.query.strip())
    if args.positional_query:
        query_parts.extend(args.positional_query)

    query = " ".join(query_parts).strip()
    repo_dir = os.path.abspath(args.repo)

    brief = run_research(
        repo_dir=repo_dir,
        query=query,
        dry_run=args.dry_run,
        model=args.model,
    )

    if args.output:
        try:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(brief + "\n")
        except OSError as e:
            sys.stderr.write(f"[-] Error writing to {args.output}: {e}\n")
            return 1

    print(brief)
    return 0


if __name__ == "__main__":
    sys.exit(main())
