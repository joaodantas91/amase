import os
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestRuntimeArtifacts(unittest.TestCase):
    def test_gitignore_excludes_amase_runtime_patterns(self):
        with open(os.path.join(REPO_ROOT, ".gitignore"), "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f.readlines()]
        self.assertIn(".amase-*", lines)
        self.assertIn(".amase_*", lines)
        self.assertIn(".amase/failures/", lines)

    def test_no_tracked_amase_runtime_files(self):
        result = subprocess.run(
            ["git", "-C", REPO_ROOT, "ls-files", ".amase-*", ".amase_*", ".amase/failures/"],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(result.stdout.strip(), "")

    def test_init_project_adds_runtime_patterns_to_gitignore(self):
        init_script = os.path.join(REPO_ROOT, "scripts", "init-project.sh")
        with tempfile.TemporaryDirectory() as tmpdir:
            gitignore = os.path.join(tmpdir, ".gitignore")
            with open(gitignore, "w", encoding="utf-8") as f:
                f.write("node_modules/")  # intentionally no trailing newline
            subprocess.run([init_script, tmpdir], capture_output=True, text=True, check=True)
            subprocess.run([init_script, tmpdir, "--heal"], capture_output=True, text=True, check=True)
            with open(gitignore, "r", encoding="utf-8") as f:
                lines = [line.strip() for line in f.readlines()]
            self.assertEqual(lines.count(".amase-*"), 1)
            self.assertEqual(lines.count(".amase_*"), 1)
            self.assertEqual(lines.count(".amase/failures/"), 1)
            self.assertIn("node_modules/", lines)

    def test_dispatch_worker_auto_commit_skips_runtime_artifacts(self):
        dispatch_script = os.path.join(REPO_ROOT, "scripts", "dispatch-worker.sh")
        with open(dispatch_script, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("':!.amase-*'", content)
        self.assertIn("':!.amase_*'", content)


if __name__ == "__main__":
    unittest.main()
