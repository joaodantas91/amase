import os
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GENERATE_AGENT_SH = os.path.join(REPO_ROOT, "scripts", "generate-agent.sh")


class TestGenerateAgent(unittest.TestCase):
    def test_bash_syntax_is_valid(self):
        res = subprocess.run(
            ["bash", "-n", GENERATE_AGENT_SH],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_prunes_comments_trailing_whitespace_and_excess_blank_lines(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            amase_dir = os.path.join(tmpdir, ".amase")
            os.makedirs(amase_dir, exist_ok=True)
            scope_path = os.path.join(amase_dir, "scope.md")
            raw_scope = (
                "# Project Scope   \n"
                "<!-- single line comment to prune -->\n"
                "\n\n\n\n"
                "## Allowed   \n"
                "<!--\n"
                "  multi-line comment block\n"
                "  should be completely removed\n"
                "-->\n"
                "- Edit scripts/ only.   \n"
                "\n\n\n"
                "- Keep markdown headings intact.\n"
            )
            with open(scope_path, "w", encoding="utf-8") as f:
                f.write(raw_scope)

            res = subprocess.run(
                [
                    "bash",
                    GENERATE_AGENT_SH,
                    "--repo",
                    tmpdir,
                    "--role",
                    "builder",
                    "--task",
                    "TASK-104: test pruning",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            out = res.stdout

            self.assertNotIn("single line comment to prune", out)
            self.assertNotIn("multi-line comment block", out)
            self.assertNotIn("<!--", out)
            self.assertNotIn("-->", out)

            self.assertIn("# Project Scope", out)
            self.assertIn("## Allowed", out)
            self.assertIn("- Edit scripts/ only.", out)
            self.assertIn("- Keep markdown headings intact.", out)
            self.assertIn("TASK-104: test pruning", out)

            # Extract the injected scope section and verify whitespace/blank-line pruning
            start = out.index("## PROJECT SCOPE BOUNDARIES (MANDATORY & ENFORCED):")
            end = out.index("## ROLE DIRECTIVES (builder):")
            scope_section = out[start:end]
            self.assertNotIn("\n\n\n", scope_section)
            for line in scope_section.splitlines():
                self.assertEqual(line, line.rstrip())
            self.assertLess(len(scope_section), len(raw_scope) + 60)

    def test_fallback_scope_when_scope_file_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            res = subprocess.run(
                ["bash", GENERATE_AGENT_SH, "--repo", tmpdir, "--role", "scout"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("Standard AMASE Rules:", res.stdout)
            self.assertIn("## SCOUT BOUNDARIES:", res.stdout)

    def test_unknown_role_and_missing_args_fail_cleanly(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_role = subprocess.run(
                ["bash", GENERATE_AGENT_SH, "--repo", tmpdir, "--role", "nonexistent"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(bad_role.returncode, 0)
            self.assertIn("Unknown persona role", bad_role.stdout + bad_role.stderr)

            missing_args = subprocess.run(
                ["bash", GENERATE_AGENT_SH],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(missing_args.returncode, 0)
            self.assertIn("Usage:", missing_args.stdout + missing_args.stderr)


if __name__ == "__main__":
    unittest.main()
