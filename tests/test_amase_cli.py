import json
import os
import shutil
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AMASE_BIN = os.path.join(REPO_ROOT, "amase")


class TestAmaseCliResearchSubcommand(unittest.TestCase):
    def test_amase_help_lists_research_subcommand(self):
        res = subprocess.run(
            [AMASE_BIN, "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        research_lines = [
            line for line in res.stdout.splitlines() if "amase research" in line
        ]
        self.assertTrue(
            research_lines, "amase --help missing research subcommand documentation"
        )

    def test_amase_research_help_forwards_to_research_script(self):
        res = subprocess.run(
            [AMASE_BIN, "research", "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("AMASE Researcher", res.stdout)
        self.assertIn("--dry-run", res.stdout)
        self.assertIn("--repo", res.stdout)
        self.assertIn("--query", res.stdout)

    def test_amase_research_dry_run_forwards_positional_query_and_repo(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with open(os.path.join(tmpdir, "pyproject.toml"), "w", encoding="utf-8") as f:
                f.write("[project]\nname = 'sample'\n")

            res = subprocess.run(
                [AMASE_BIN, "research", "--dry-run", "--repo", tmpdir, "auth flow"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("# Research Brief: auth flow", res.stdout)
            self.assertIn("## Architectural Overview & Key Files", res.stdout)
            self.assertIn("## Dependency Manifests & Constraints", res.stdout)
            self.assertIn("pyproject.toml", res.stdout)

    def test_amase_research_dry_run_writes_output_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = os.path.join(tmpdir, "brief.md")
            res = subprocess.run(
                [
                    AMASE_BIN,
                    "research",
                    "--dry-run",
                    "--repo",
                    tmpdir,
                    "-q",
                    "cli routing",
                    "-o",
                    out_path,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertTrue(os.path.isfile(out_path))
            with open(out_path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("# Research Brief: cli routing", content)

    def test_amase_research_invalid_flag_exits_nonzero(self):
        res = subprocess.run(
            [AMASE_BIN, "research", "--nonexistent-flag"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(res.returncode, 0)

    def test_amase_version_flags_and_subcommand(self):
        with open(os.path.join(REPO_ROOT, "VERSION"), "r", encoding="utf-8") as f:
            expected_version = f.read().strip()
        for flag in ["--version", "-v", "version"]:
            res = subprocess.run(
                [AMASE_BIN, flag],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, f"amase {flag} exited with {res.returncode}")
            self.assertIn(f"AMASE v{expected_version}", res.stdout.strip())

    def test_autonomous_loop_does_not_auto_append_scout_findings_to_backlog(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_dir = os.path.join(tmpdir, "repo")
            os.makedirs(os.path.join(repo_dir, ".amase"), exist_ok=True)
            subprocess.run(["git", "init", repo_dir], capture_output=True, check=True)
            subprocess.run(["git", "-C", repo_dir, "config", "user.name", "Test"], capture_output=True, check=True)
            subprocess.run(["git", "-C", repo_dir, "config", "user.email", "test@example.com"], capture_output=True, check=True)

            with open(os.path.join(repo_dir, ".amase", "config.json"), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "schema_version": 3,
                        "mode": "autonomous",
                        "discovery": {"enabled": True, "max_slices": 2},
                        "concurrency": "sequential",
                    },
                    f,
                )
            with open(os.path.join(repo_dir, ".amase", "scope.md"), "w", encoding="utf-8") as f:
                f.write("Allowed: scripts/\n")
            with open(os.path.join(repo_dir, ".amase", "test-gate.sh"), "w", encoding="utf-8") as f:
                f.write("#!/usr/bin/env bash\nexit 0\n")
            backlog_path = os.path.join(repo_dir, "BACKLOG.md")
            original_backlog = "# Backlog\n\n- [x] **TASK-01: Completed task**\n"
            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write(original_backlog)
            with open(os.path.join(repo_dir, "VERSION"), "w", encoding="utf-8") as f:
                f.write("0.1.0\n")
            with open(os.path.join(repo_dir, "CHANGELOG.md"), "w", encoding="utf-8") as f:
                f.write("# Changelog\n")

            subprocess.run(["git", "-C", repo_dir, "add", "."], capture_output=True, check=True)
            subprocess.run(["git", "-C", repo_dir, "commit", "-m", "init"], capture_output=True, check=True)

            runner_dir = os.path.join(tmpdir, "runner")
            os.makedirs(os.path.join(runner_dir, "scripts"), exist_ok=True)
            runner_amase = os.path.join(runner_dir, "amase")
            shutil.copy2(AMASE_BIN, runner_amase)
            os.chmod(runner_amase, 0o755)
            marker_path = os.path.join(tmpdir, "scout-invoked")
            fake_scout = os.path.join(runner_dir, "scripts", "scout.py")
            with open(fake_scout, "w", encoding="utf-8") as f:
                f.write(
                    "#!/usr/bin/env python3\n"
                    "import pathlib\n"
                    f"pathlib.Path({marker_path!r}).write_text('invoked')\n"
                    "print('- [ ] **TASK-99: Speculative auto-added task**')\n"
                )
            os.chmod(fake_scout, 0o755)

            env = os.environ.copy()
            env.pop("AMASE_ONCE", None)
            res = subprocess.run(
                [runner_amase, "--no-release", "--no-inhibit", repo_dir],
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertFalse(os.path.exists(marker_path), "Scout must not run automatically")
            self.assertNotIn("Running automatic SemVer release", res.stdout)
            with open(backlog_path, "r", encoding="utf-8") as f:
                self.assertEqual(f.read(), original_backlog)
            with open(os.path.join(repo_dir, "VERSION"), "r", encoding="utf-8") as f:
                self.assertEqual(f.read().strip(), "0.1.0")


if __name__ == "__main__":
    unittest.main()
