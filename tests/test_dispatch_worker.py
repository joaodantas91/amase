"""TASK-180: dispatcher syntax errors must fail loudly, not hide behind FLEET_EXHAUSTED."""

import re
import shlex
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


class TestQuotaRecordScope(unittest.TestCase):
    """TASK-ENG-01: post-run quota recording must only see THIS model's bytes."""

    CONDITION_RE = re.compile(
        r'(?m)^  if \[\[ -f "\$LOG_FILE" \]\].*grep -qiE "\$QUOTA_PATTERN".*then$'
    )

    def _condition(self) -> str:
        source = DISPATCH_SCRIPT.read_text(encoding="utf-8")
        match = self.CONDITION_RE.search(source)
        self.assertIsNotNone(
            match,
            "post-run quota record condition not found in dispatch-worker.sh",
        )
        return match.group(0)

    def _eval_condition(self, log_bytes: bytes, offset: int) -> bool:
        condition = self._condition()
        with tempfile.TemporaryDirectory() as tmpdir:
            log_file = Path(tmpdir) / "worker.log"
            log_file.write_bytes(log_bytes)
            script = (
                f'LOG_FILE={shlex.quote(str(log_file))}\n'
                f'INIT_LOG_OFFSET={int(offset)}\n'
                f'QUOTA_PATTERN={shlex.quote("Free usage limit reached|rate_limit_exceeded|insufficient_quota|exceeded your current quota|quota exceeded|HTTP 429")}\n'
                f"if {condition.strip().removesuffix('then').rstrip('; ').removeprefix('if ').strip()}; then exit 0; else exit 1; fi\n"
            )
            result = subprocess.run(
                ["bash", "-c", script],
                capture_output=True,
                text=True,
                check=False,
            )
        return result.returncode == 0

    def test_stale_quota_from_previous_model_does_not_record(self):
        """Quota text logged BEFORE this model's offset must not trigger recording."""
        stale = b"model A: Free usage limit reached\n"
        fresh = b"model B: test gate failed (exit 1)\n"
        self.assertFalse(
            self._eval_condition(stale + fresh, offset=len(stale)),
            "a stale quota line from a previous model must not record the current model as exhausted",
        )

    def test_quota_logged_during_this_model_records(self):
        """Quota text appended DURING this model's attempt must trigger recording."""
        stale = b"model A: exited normally\n"
        fresh = b"model B: HTTP 429 rate_limit_exceeded\n"
        self.assertTrue(
            self._eval_condition(stale + fresh, offset=len(stale)),
            "a real quota error logged during the current model must trigger recording",
        )

    def test_no_unscoped_quota_grep_remains(self):
        source = DISPATCH_SCRIPT.read_text(encoding="utf-8")
        self.assertIsNone(
            re.search(r'(?m)^\s*if grep -qiE "\$QUOTA_PATTERN" "\$LOG_FILE"', source),
            "post-run quota recording must be scoped to per-model log bytes",
        )


if __name__ == "__main__":
    unittest.main()
