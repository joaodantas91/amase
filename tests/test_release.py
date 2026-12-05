import os
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import release  # noqa: E402


def _init_git_repo(repo_dir: Path, version: str = "1.2.3") -> None:
    """Initialize a temporary git repo with an initial commit and VERSION."""
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=repo_dir, check=True, capture_output=True)
    (repo_dir / "VERSION").write_text(f"{version}\n", encoding="utf-8")
    subprocess.run(["git", "add", "VERSION"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "chore: initial commit"], cwd=repo_dir, check=True, capture_output=True)


def _git_commit(repo_dir: Path, filename: str, content: str, message: str) -> None:
    """Create/update a file and commit it."""
    (repo_dir / filename).write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", filename], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", message], cwd=repo_dir, check=True, capture_output=True)


class TestSemverHelpers(unittest.TestCase):
    def test_parse_and_bump_semver(self):
        self.assertEqual(release.parse_semver("1.2.3"), (1, 2, 3))
        self.assertEqual(release.parse_semver("v2.0.1\n"), (2, 0, 1))
        self.assertEqual(release.bump_semver("1.2.3", "patch"), "1.2.4")
        self.assertEqual(release.bump_semver("1.2.3", "minor"), "1.3.0")
        self.assertEqual(release.bump_semver("1.2.3", "major"), "2.0.0")

    def test_invalid_semver_raises(self):
        with self.assertRaises(ValueError):
            release.parse_semver("1.2")
        with self.assertRaises(ValueError):
            release.bump_semver("1.2.3", "invalid")


class TestRecordUnreleased(unittest.TestCase):
    def test_record_creates_changelog_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(repo)
            rc = release.main(["record-unreleased", "--repo", str(repo), "--task", "TASK-01", "--message", "feat: add release helper"])
            self.assertEqual(rc, 0)
            changelog = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
            self.assertIn("## [Unreleased]", changelog)
            self.assertIn("### Added", changelog)
            self.assertIn("- **TASK-01:** feat: add release helper", changelog)

            # Deduplicate identical entry
            rc2 = release.main(["record-unreleased", "--repo", str(repo), "--task", "TASK-01", "--message", "feat: add release helper"])
            self.assertEqual(rc2, 0)
            changelog2 = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
            self.assertEqual(changelog2.count("**TASK-01:** feat: add release helper"), 1)

    def test_record_infers_from_latest_commit_and_respects_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(repo)
            _git_commit(repo, "app.py", "print(1)\n", "fix: resolve crash on startup")

            rc_dry = release.main(["record-unreleased", "--repo", str(repo), "--dry-run"])
            self.assertEqual(rc_dry, 0)
            self.assertFalse((repo / "CHANGELOG.md").exists())

            rc = release.main(["record-unreleased", "--repo", str(repo)])
            self.assertEqual(rc, 0)
            changelog = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
            self.assertIn("### Fixed", changelog)
            self.assertIn("- fix: resolve crash on startup", changelog)


class TestReleaseBumpsAndGitTagging(unittest.TestCase):
    def test_patch_minor_major_and_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(repo, version="1.0.0")
            release.main(["record-unreleased", "--repo", str(repo), "-m", "fix: bug one"])

            # Dry run leaves VERSION, CHANGELOG, and tags untouched
            rc_dry = release.main(["patch", "--repo", str(repo), "--dry-run"])
            self.assertEqual(rc_dry, 0)
            self.assertEqual((repo / "VERSION").read_text(encoding="utf-8").strip(), "1.0.0")
            tags_dry = subprocess.run(["git", "tag"], cwd=repo, capture_output=True, text=True, check=True)
            self.assertEqual(tags_dry.stdout.strip(), "")

            # Real patch release
            rc = release.main(["patch", "--repo", str(repo), "--date", "2026-12-04"])
            self.assertEqual(rc, 0)
            self.assertEqual((repo / "VERSION").read_text(encoding="utf-8").strip(), "1.0.1")
            changelog = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
            self.assertIn("## [Unreleased]", changelog)
            self.assertIn("## [1.0.1] - 2026-12-04", changelog)
            self.assertIn("- fix: bug one", changelog)
            tags = subprocess.run(["git", "tag"], cwd=repo, capture_output=True, text=True, check=True)
            self.assertIn("v1.0.1", tags.stdout.splitlines())

            # Minor release
            release.main(["record-unreleased", "--repo", str(repo), "-m", "feat: new flag"])
            rc_minor = release.main(["minor", "--repo", str(repo), "--date", "2026-12-05"])
            self.assertEqual(rc_minor, 0)
            self.assertEqual((repo / "VERSION").read_text(encoding="utf-8").strip(), "1.1.0")

            # Major release
            rc_major = release.main(["major", "--repo", str(repo), "--date", "2026-12-06"])
            self.assertEqual(rc_major, 0)
            self.assertEqual((repo / "VERSION").read_text(encoding="utf-8").strip(), "2.0.0")

    def test_auto_bump_detection_from_commits_and_unreleased(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(repo, version="0.5.0")
            subprocess.run(["git", "tag", "-a", "v0.5.0", "-m", "v0.5.0"], cwd=repo, check=True, capture_output=True)

            # No commits since tag and no changelog -> no-op
            rc_noop = release.main(["auto", "--repo", str(repo)])
            self.assertEqual(rc_noop, 0)
            self.assertEqual((repo / "VERSION").read_text(encoding="utf-8").strip(), "0.5.0")

            # Feature commit -> minor
            _git_commit(repo, "f1.py", "x = 1\n", "feat: add feature x")
            rc_minor = release.main(["auto", "--repo", str(repo), "--date", "2026-12-04"])
            self.assertEqual(rc_minor, 0)
            self.assertEqual((repo / "VERSION").read_text(encoding="utf-8").strip(), "0.6.0")

            # Breaking commit -> major
            _git_commit(repo, "f2.py", "x = 2\n", "feat!: drop legacy api")
            rc_major = release.main(["auto", "--repo", str(repo), "--date", "2026-12-04"])
            self.assertEqual(rc_major, 0)
            self.assertEqual((repo / "VERSION").read_text(encoding="utf-8").strip(), "1.0.0")

    def test_duplicate_tag_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_git_repo(repo, version="1.0.0")
            subprocess.run(["git", "tag", "v1.0.1"], cwd=repo, check=True, capture_output=True)
            rc = release.main(["patch", "--repo", str(repo)])
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
