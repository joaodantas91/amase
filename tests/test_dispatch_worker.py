"""TASK-180: dispatcher syntax errors must fail loudly, not hide behind FLEET_EXHAUSTED."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
DISPATCH_SCRIPT = SCRIPTS_DIR / "dispatch-worker.sh"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import engine_incident  # noqa: E402


def _bash_n(path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["bash", "-n", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )


class TestDispatchWorkerSyntaxCheck(unittest.TestCase):
    def test_real_dispatcher_passes_bash_n(self):
        result = _bash_n(DISPATCH_SCRIPT)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_broken_copy_fails_bash_n(self):
        """The check is non-vacuous: a syntax error must yield a non-zero exit."""
        with tempfile.TemporaryDirectory() as tmpdir:
            broken = Path(tmpdir) / "dispatch-worker.sh"
            broken.write_text(
                DISPATCH_SCRIPT.read_text(encoding="utf-8") + "\nif [[ ; then\n",
                encoding="utf-8",
            )
            result = _bash_n(broken)
            self.assertNotEqual(
                result.returncode,
                0,
                "bash -n must reject a deliberately broken dispatcher",
            )

    def test_dispatcher_guards_generated_runner_with_plain_bash_n(self):
        source = DISPATCH_SCRIPT.read_text(encoding="utf-8")
        self.assertIn('bash -n "$RUNNER_SCRIPT"', source)
        self.assertNotIn("py_compile", source)


class TestEngineIncidentSyntaxCriteria(unittest.TestCase):
    def test_shell_target_uses_plain_bash_n(self):
        self.assertEqual(
            engine_incident.syntax_check_command("scripts/dispatch-worker.sh"),
            "bash -n scripts/dispatch-worker.sh",
        )

    def test_python_target_uses_py_compile(self):
        self.assertEqual(
            engine_incident.syntax_check_command("scripts/engine_incident.py"),
            "python3 -m py_compile scripts/engine_incident.py",
        )

    def test_generated_criteria_has_no_vacuous_fallback(self):
        criteria = engine_incident.syntax_check_command("scripts/dispatch-worker.sh")
        self.assertNotIn("||", criteria)
        self.assertNotIn("2>/dev/null", criteria)


if __name__ == "__main__":
    unittest.main()
