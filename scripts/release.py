#!/usr/bin/env python3
"""AMASE SemVer Release Helper.

Manages Semantic Versioning (VERSION), Keep-a-Changelog (CHANGELOG.md),
unreleased entry recording, automatic bump detection, and git tagging.

Usage:
    python3 scripts/release.py record-unreleased [--repo <dir>] [--task <id>] [--message <msg>] [--category <cat>] [--dry-run]
    python3 scripts/release.py auto [--repo <dir>] [--dry-run] [--no-commit] [--no-tag]
    python3 scripts/release.py patch [--repo <dir>] [--dry-run] [--no-commit] [--no-tag]
    python3 scripts/release.py minor [--repo <dir>] [--dry-run] [--no-commit] [--no-tag]
    python3 scripts/release.py major [--repo <dir>] [--dry-run] [--no-commit] [--no-tag]
"""

import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
CONVENTIONAL_RE = re.compile(
    r"^(?P<type>[a-zA-Z]+)(?:\([^)]+\))?(?P<breaking>!)?:\s*(?P<desc>.+)$"
)
UNRELEASED_HEADER_RE = re.compile(r"^##\s+\[Unreleased\]\s*$", re.IGNORECASE)
VERSION_HEADER_RE = re.compile(r"^##\s+\[[^\]]+\]")

DEFAULT_CHANGELOG_HEADER = """# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]
"""

CATEGORY_MAP = {
    "feat": "Added",
    "fix": "Fixed",
    "perf": "Changed",
    "refactor": "Changed",
    "docs": "Changed",
    "chore": "Changed",
    "build": "Changed",
    "ci": "Changed",
    "test": "Changed",
    "style": "Changed",
    "revert": "Removed",
}

BUMP_ORDER = {"none": 0, "patch": 1, "minor": 2, "major": 3}


def parse_semver(version_str: str) -> Tuple[int, int, int]:
    """Parse a X.Y.Z SemVer string into a (major, minor, patch) tuple."""
    cleaned = version_str.strip().lstrip("v")
    match = SEMVER_RE.match(cleaned)
    if not match:
        raise ValueError(f"Invalid SemVer string: {version_str!r}")
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def bump_semver(version_str: str, bump_type: str) -> str:
    """Return the next SemVer string for 'patch', 'minor', or 'major'."""
    major, minor, patch = parse_semver(version_str)
    if bump_type == "major":
        return f"{major + 1}.0.0"
    if bump_type == "minor":
        return f"{major}.{minor + 1}.0"
    if bump_type == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise ValueError(f"Unsupported bump type: {bump_type!r}")


def read_version(repo_dir: Path) -> str:
    """Read and validate the current version from VERSION, defaulting to 0.1.0 if missing."""
    version_file = repo_dir / "VERSION"
    if not version_file.exists():
        return "0.1.0"
    raw = version_file.read_text(encoding="utf-8").strip()
    parse_semver(raw)
    return raw


def _run_git(repo_dir: Path, args: List[str], check: bool = True) -> subprocess.CompletedProcess:
    """Execute a git command inside repo_dir."""
    return subprocess.run(
        ["git", *args],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        check=check,
    )


def _is_git_repo(repo_dir: Path) -> bool:
    """Return True if repo_dir is inside a git working tree."""
    res = _run_git(repo_dir, ["rev-parse", "--is-inside-work-tree"], check=False)
    return res.returncode == 0 and res.stdout.strip() == "true"


def get_latest_tag(repo_dir: Path) -> Optional[str]:
    """Return the most recent reachable git tag, or None if no tags exist."""
    if not _is_git_repo(repo_dir):
        return None
    res = _run_git(repo_dir, ["describe", "--tags", "--abbrev=0"], check=False)
    if res.returncode != 0:
        return None
    tag = res.stdout.strip()
    return tag or None


def get_commits_since_tag(repo_dir: Path, tag: Optional[str]) -> List[Dict[str, str]]:
    """Return a list of {'subject': ..., 'body': ...} commits since tag (or all commits)."""
    if not _is_git_repo(repo_dir):
        return []
    rev_range = f"{tag}..HEAD" if tag else "HEAD"
    sep_field = "\x1f"
    sep_record = "\x1e"
    res = _run_git(
        repo_dir,
        ["log", rev_range, f"--pretty=format:%s{sep_field}%b{sep_record}"],
        check=False,
    )
    if res.returncode != 0 or not res.stdout.strip():
        return []
    commits: List[Dict[str, str]] = []
    for record in res.stdout.split(sep_record):
        record = record.strip()
        if not record:
            continue
        parts = record.split(sep_field, 1)
        subject = parts[0].strip()
        body = parts[1].strip() if len(parts) > 1 else ""
        if subject:
            commits.append({"subject": subject, "body": body})
    return commits


def classify_message(message: str, explicit_category: Optional[str] = None) -> Tuple[str, str]:
    """Classify a commit or task message into (category, bump_level)."""
    match = CONVENTIONAL_RE.match(message.strip())
    is_breaking = "BREAKING CHANGE" in message or "BREAKING:" in message
    if match:
        ctype = match.group("type").lower()
        if match.group("breaking"):
            is_breaking = True
        if is_breaking:
            return explicit_category or "Breaking", "major"
        if ctype == "feat":
            return explicit_category or "Added", "minor"
        category = explicit_category or CATEGORY_MAP.get(ctype, "Changed")
        return category, "patch"
    if is_breaking:
        return explicit_category or "Breaking", "major"
    return explicit_category or "Changed", "patch"


def _extract_unreleased_bounds(lines: List[str]) -> Tuple[int, int]:
    """Return (header_idx, end_idx) for the ## [Unreleased] section, or (-1, -1)."""
    start_idx = -1
    for i, line in enumerate(lines):
        if UNRELEASED_HEADER_RE.match(line.strip()):
            start_idx = i
            break
    if start_idx == -1:
        return -1, -1
    end_idx = len(lines)
    for i in range(start_idx + 1, len(lines)):
        if VERSION_HEADER_RE.match(lines[i].strip()):
            end_idx = i
            break
    return start_idx, end_idx


def get_unreleased_lines(changelog_text: str) -> List[str]:
    """Return non-empty content lines inside ## [Unreleased]."""
    lines = changelog_text.splitlines()
    start_idx, end_idx = _extract_unreleased_bounds(lines)
    if start_idx == -1:
        return []
    return [ln for ln in lines[start_idx + 1 : end_idx] if ln.strip()]


def detect_bump_from_unreleased(unreleased_lines: List[str]) -> str:
    """Infer bump level ('none', 'patch', 'minor', 'major') from [Unreleased] lines."""
    if not unreleased_lines:
        return "none"
    level = "patch"
    current_section = ""
    for line in unreleased_lines:
        stripped = line.strip()
        if stripped.startswith("### "):
            current_section = stripped[4:].strip().lower()
            if "breaking" in current_section:
                return "major"
            if current_section == "added" and BUMP_ORDER[level] < BUMP_ORDER["minor"]:
                level = "minor"
        elif stripped.startswith("- ") or stripped.startswith("* "):
            if "BREAKING" in stripped or re.search(r"^[*-]\s+[a-zA-Z]+(?:\([^)]+\))?!:", stripped):
                return "major"
            if current_section == "added" and BUMP_ORDER[level] < BUMP_ORDER["minor"]:
                level = "minor"
    return level


def detect_bump_from_commits(commits: List[Dict[str, str]]) -> str:
    """Infer bump level ('none', 'patch', 'minor', 'major') from git commits."""
    if not commits:
        return "none"
    level = "patch"
    for commit in commits:
        subject = commit.get("subject", "")
        body = commit.get("body", "")
        if "BREAKING CHANGE" in body or "BREAKING CHANGE" in subject:
            return "major"
        _, msg_level = classify_message(subject)
        if BUMP_ORDER[msg_level] > BUMP_ORDER[level]:
            level = msg_level
    return level


def detect_auto_bump(repo_dir: Path) -> str:
    """Determine automatic SemVer bump ('none', 'patch', 'minor', 'major')."""
    changelog_path = repo_dir / "CHANGELOG.md"
    unreleased_level = "none"
    if changelog_path.exists():
        unreleased = get_unreleased_lines(changelog_path.read_text(encoding="utf-8"))
        unreleased_level = detect_bump_from_unreleased(unreleased)

    tag = get_latest_tag(repo_dir)
    commits = get_commits_since_tag(repo_dir, tag)
    commit_level = detect_bump_from_commits(commits)

    if BUMP_ORDER[unreleased_level] >= BUMP_ORDER[commit_level]:
        return unreleased_level
    return commit_level


def insert_unreleased_entry(
    changelog_text: str,
    entry: str,
    category: str = "Changed",
) -> str:
    """Insert a bullet entry under ## [Unreleased] -> ### <category> if not already present."""
    if not changelog_text.strip():
        changelog_text = DEFAULT_CHANGELOG_HEADER

    lines = changelog_text.splitlines()
    start_idx, end_idx = _extract_unreleased_bounds(lines)
    if start_idx == -1:
        # Prepend [Unreleased] section after top-level heading or at top
        insert_at = 0
        for i, ln in enumerate(lines):
            if ln.startswith("## "):
                insert_at = i
                break
        else:
            insert_at = len(lines)
        new_block = ["## [Unreleased]", f"### {category}", f"- {entry}", ""]
        updated = lines[:insert_at] + new_block + lines[insert_at:]
        return "\n".join(updated).rstrip() + "\n"

    section_lines = lines[start_idx + 1 : end_idx]
    bullet = f"- {entry}"
    if any(ln.strip() == bullet for ln in section_lines):
        return changelog_text if changelog_text.endswith("\n") else changelog_text + "\n"

    cat_header = f"### {category}"
    cat_idx = -1
    for i, ln in enumerate(section_lines):
        if ln.strip().lower() == cat_header.lower():
            cat_idx = i
            break

    if cat_idx != -1:
        # Insert at end of this category subsection
        insert_pos = cat_idx + 1
        while insert_pos < len(section_lines) and not section_lines[insert_pos].strip().startswith("### "):
            insert_pos += 1
        # Place before trailing blank lines inside the subsection
        while insert_pos > cat_idx + 1 and not section_lines[insert_pos - 1].strip():
            insert_pos -= 1
        section_lines.insert(insert_pos, bullet)
    else:
        # Append new ### <category> subsection at end of [Unreleased]
        while section_lines and not section_lines[-1].strip():
            section_lines.pop()
        if section_lines:
            section_lines.append("")
        section_lines.extend([cat_header, bullet, ""])

    updated = lines[: start_idx + 1] + section_lines + lines[end_idx:]
    return "\n".join(updated).rstrip() + "\n"


def promote_unreleased_to_version(
    changelog_text: str,
    new_version: str,
    release_date: Optional[str] = None,
    fallback_commits: Optional[List[Dict[str, str]]] = None,
) -> str:
    """Move ## [Unreleased] entries into ## [<new_version>] - YYYY-MM-DD."""
    date_str = release_date or datetime.date.today().isoformat()
    if not changelog_text.strip():
        changelog_text = DEFAULT_CHANGELOG_HEADER

    lines = changelog_text.splitlines()
    start_idx, end_idx = _extract_unreleased_bounds(lines)

    if start_idx == -1:
        body_lines = [f"- Release {new_version}"]
        if fallback_commits:
            body_lines = [f"- {c['subject']}" for c in fallback_commits]
        new_section = ["## [Unreleased]", "", f"## [{new_version}] - {date_str}", *body_lines, ""]
        return "\n".join([*lines, "", *new_section]).strip() + "\n"

    unreleased_body = [ln for ln in lines[start_idx + 1 : end_idx]]
    # Trim leading/trailing blank lines
    while unreleased_body and not unreleased_body[0].strip():
        unreleased_body.pop(0)
    while unreleased_body and not unreleased_body[-1].strip():
        unreleased_body.pop()

    if not unreleased_body:
        if fallback_commits:
            unreleased_body = [f"- {c['subject']}" for c in fallback_commits]
        else:
            unreleased_body = [f"- Release {new_version}"]

    new_section = [
        "## [Unreleased]",
        "",
        f"## [{new_version}] - {date_str}",
        *unreleased_body,
        "",
    ]
    updated = lines[:start_idx] + new_section + lines[end_idx:]
    return "\n".join(updated).rstrip() + "\n"


def cmd_record_unreleased(
    repo_dir: Path,
    message: Optional[str] = None,
    task_id: Optional[str] = None,
    category: Optional[str] = None,
    dry_run: bool = False,
) -> int:
    """Record a change entry into CHANGELOG.md under ## [Unreleased]."""
    msg = (message or "").strip()
    if not msg and _is_git_repo(repo_dir):
        res = _run_git(repo_dir, ["log", "-1", "--pretty=%s"], check=False)
        if res.returncode == 0:
            msg = res.stdout.strip()
    if not msg:
        print("Error: no message provided and unable to read latest git commit.", file=sys.stderr)
        return 1

    inferred_cat, _ = classify_message(msg, explicit_category=category)
    entry = f"**{task_id}:** {msg}" if task_id and task_id not in msg else msg

    changelog_path = repo_dir / "CHANGELOG.md"
    existing = changelog_path.read_text(encoding="utf-8") if changelog_path.exists() else DEFAULT_CHANGELOG_HEADER
    updated = insert_unreleased_entry(existing, entry, category=inferred_cat)

    if dry_run:
        print(f"[dry-run] Would record under [Unreleased] -> ### {inferred_cat}: - {entry}")
        return 0

    changelog_path.write_text(updated, encoding="utf-8")
    print(f"[+] Recorded unreleased entry under ### {inferred_cat}: {entry}")
    return 0


def cmd_release(
    repo_dir: Path,
    mode: str,
    dry_run: bool = False,
    no_commit: bool = False,
    no_tag: bool = False,
    release_date: Optional[str] = None,
) -> int:
    """Execute a SemVer bump ('auto', 'patch', 'minor', 'major'), update files, commit, and tag."""
    current_version = read_version(repo_dir)
    bump_type = detect_auto_bump(repo_dir) if mode == "auto" else mode

    if bump_type == "none":
        print("[+] No unreleased changes detected; skipping release.")
        return 0

    new_version = bump_semver(current_version, bump_type)
    tag_name = f"v{new_version}"

    changelog_path = repo_dir / "CHANGELOG.md"
    existing_changelog = (
        changelog_path.read_text(encoding="utf-8") if changelog_path.exists() else DEFAULT_CHANGELOG_HEADER
    )
    latest_tag = get_latest_tag(repo_dir)
    commits = get_commits_since_tag(repo_dir, latest_tag)
    updated_changelog = promote_unreleased_to_version(
        existing_changelog,
        new_version,
        release_date=release_date,
        fallback_commits=commits,
    )

    if dry_run:
        print(f"[dry-run] Bump: {current_version} -> {new_version} ({bump_type})")
        print(f"[dry-run] Would update {repo_dir / 'VERSION'} and {changelog_path}")
        if not no_commit:
            print(f"[dry-run] Would commit: chore(release): {tag_name}")
        if not no_tag:
            print(f"[dry-run] Would create git tag: {tag_name}")
        return 0

    (repo_dir / "VERSION").write_text(f"{new_version}\n", encoding="utf-8")
    changelog_path.write_text(updated_changelog, encoding="utf-8")
    print(f"[+] Bumped version: {current_version} -> {new_version} ({bump_type})")

    if _is_git_repo(repo_dir):
        if not no_commit:
            _run_git(repo_dir, ["add", "VERSION", "CHANGELOG.md"])
            status = _run_git(repo_dir, ["diff", "--cached", "--name-only"])
            if status.stdout.strip():
                _run_git(repo_dir, ["commit", "-m", f"chore(release): {tag_name}"])
                print(f"[+] Committed release {tag_name}")
        if not no_tag:
            existing_tag = _run_git(repo_dir, ["tag", "-l", tag_name], check=False)
            if existing_tag.stdout.strip() == tag_name:
                print(f"Error: git tag {tag_name} already exists.", file=sys.stderr)
                return 1
            _run_git(repo_dir, ["tag", "-a", tag_name, "-m", f"Release {tag_name}"])
            print(f"[+] Created git tag {tag_name}")

    return 0


def build_parser() -> argparse.ArgumentParser:
    """Construct CLI argument parser."""
    parser = argparse.ArgumentParser(description="AMASE SemVer Release Helper")
    subparsers = parser.add_subparsers(dest="command", required=True)

    rec = subparsers.add_parser("record-unreleased", help="Record an entry under CHANGELOG.md [Unreleased]")
    rec.add_argument("--repo", default=".", help="Repository root directory")
    rec.add_argument("--task", default=None, help="Optional task ID (e.g. TASK-01)")
    rec.add_argument("--message", "-m", default=None, help="Entry description (defaults to latest git commit)")
    rec.add_argument("--category", "-c", default=None, help="Changelog subsection (Added, Changed, Fixed, Breaking)")
    rec.add_argument("--dry-run", action="store_true", help="Preview changes without modifying files")

    for mode in ("auto", "patch", "minor", "major"):
        sub = subparsers.add_parser(mode, help=f"Perform a {mode} SemVer release")
        sub.add_argument("--repo", default=".", help="Repository root directory")
        sub.add_argument("--dry-run", action="store_true", help="Preview release without modifying files or git")
        sub.add_argument("--no-commit", action="store_true", help="Do not create a git release commit")
        sub.add_argument("--no-tag", action="store_true", help="Do not create a git tag")
        sub.add_argument("--date", default=None, help="Override release date (YYYY-MM-DD)")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)
    repo_dir = Path(args.repo).resolve()

    if args.command == "record-unreleased":
        return cmd_record_unreleased(
            repo_dir=repo_dir,
            message=args.message,
            task_id=args.task,
            category=args.category,
            dry_run=args.dry_run,
        )

    return cmd_release(
        repo_dir=repo_dir,
        mode=args.command,
        dry_run=args.dry_run,
        no_commit=args.no_commit,
        no_tag=args.no_tag,
        release_date=args.date,
    )


if __name__ == "__main__":
    sys.exit(main())
