import os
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


if __name__ == "__main__":
    unittest.main()
