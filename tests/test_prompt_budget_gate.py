"""Tests for 3KB prompt token budget enforcement in .amase/test-gate.sh (TASK-183)."""

import os
import shutil
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE_SCRIPT = os.path.join(REPO_ROOT, ".amase", "test-gate.sh")


def _build_gate_repo(tmpdir: str, prompt_content: str) -> str:
    """Create a minimal repository containing the real gate and audit scripts."""
    os.makedirs(os.path.join(tmpdir, ".amase"), exist_ok=True)
    os.makedirs(os.path.join(tmpdir, "scripts"), exist_ok=True)
    os.makedirs(os.path.join(tmpdir, "personas"), exist_ok=True)
    os.makedirs(os.path.join(tmpdir, "prompts"), exist_ok=True)
    os.makedirs(os.path.join(tmpdir, "skills"), exist_ok=True)

    shutil.copy2(GATE_SCRIPT, os.path.join(tmpdir, ".amase", "test-gate.sh"))
    with open(os.path.join(tmpdir, ".amase", "scope.md"), "w", encoding="utf-8") as f:
        f.write("# Scope\n\nKeep prompts under 3KB.\n")

    shutil.copy2(os.path.join(REPO_ROOT, "amase"), os.path.join(tmpdir, "amase"))
    for name in ("generate-agent.sh", "prune-prompt.py", "token_audit.py"):
        shutil.copy2(
            os.path.join(REPO_ROOT, "scripts", name),
            os.path.join(tmpdir, "scripts", name),
        )
    shutil.copy2(
        os.path.join(REPO_ROOT, "personas", "builder.md"),
        os.path.join(tmpdir, "personas", "builder.md"),
    )
    with open(os.path.join(tmpdir, "prompts", "sample.md"), "w", encoding="utf-8") as f:
        f.write(prompt_content)

    os.makedirs(os.path.join(tmpdir, ".agents"), exist_ok=True)
    os.symlink("../skills", os.path.join(tmpdir, ".agents", "skills"))
    return tmpdir


class TestPromptBudgetGate(unittest.TestCase):
    def test_gate_invokes_strict_token_audit(self):
        with open(GATE_SCRIPT, "r", encoding="utf-8") as f:
            gate_source = f.read()
        self.assertIn("token_audit.py --strict", gate_source)

    def test_gate_fails_when_prompt_exceeds_default_max_bytes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _build_gate_repo(tmpdir, "A" * 4000)
            res = subprocess.run(
                ["bash", ".amase/test-gate.sh"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(
                res.returncode,
                0,
                f"gate should fail on oversized prompt:\n{res.stdout}\n{res.stderr}",
            )
            self.assertIn("Enforcing prompt 3KB token budget", res.stdout)
            self.assertIn("BLOAT", res.stdout)

    def test_gate_passes_when_prompts_within_budget(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            _build_gate_repo(tmpdir, "# Sample Prompt\nTerse instruction.\n")
            res = subprocess.run(
                ["bash", ".amase/test-gate.sh"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                res.returncode,
                0,
                f"gate should pass within budget:\n{res.stdout}\n{res.stderr}",
            )
            self.assertIn("Prompt and persona files within 3KB budget", res.stdout)


if __name__ == "__main__":
    unittest.main()
