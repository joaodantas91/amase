import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
DISPATCH_SCRIPT = REPO_ROOT / "scripts" / "dispatch-worker.sh"


def _extract_runner_script() -> str:
    lines = DISPATCH_SCRIPT.read_text(encoding="utf-8").splitlines()
    capturing = False
    runner_lines = []
    for line in lines:
        if not capturing and line.strip() == "cat > \"$RUNNER_SCRIPT\" <<'EOF'":
            capturing = True
            continue
        if capturing:
            if line == "EOF":
                break
            runner_lines.append(line)
    assert runner_lines, "Could not locate generated runner script in dispatch-worker.sh"
    return "\n".join(runner_lines) + "\n"


class TestDispatchFailover(unittest.TestCase):
    def _run_runner(self, log_contents: str, fake_worker_body: str, marker: Path) -> subprocess.CompletedProcess:
        runner_src = _extract_runner_script()
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            worktree = tmp / "worktree"
            worktree.mkdir()
            (worktree / ".amase-task-prompt.txt").write_text("do the task\n", encoding="utf-8")
            orchestrator = tmp / "orchestrator"
            orchestrator.mkdir()

            log_file = worktree / ".amase-worker.log"
            log_file.write_text(log_contents, encoding="utf-8")
            done_file = worktree / ".amase-done"

            fake_worker = tmp / "fake-opencode"
            fake_worker.write_text(
                "#!/usr/bin/env bash\n"
                "set -euo pipefail\n"
                f"MARKER={str(marker)!r}\n"
                + fake_worker_body,
                encoding="utf-8",
            )
            fake_worker.chmod(fake_worker.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

            runner = tmp / "runner.sh"
            runner.write_text(runner_src, encoding="utf-8")
            runner.chmod(runner.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

            env = dict(os.environ)
            env["HOME"] = str(tmp)
            return subprocess.run(
                [
                    "bash",
                    str(runner),
                    str(worktree),
                    str(fake_worker),
                    str(log_file),
                    str(done_file),
                    "0",
                    str(orchestrator),
                    "opencode/fake-model",
                ],
                env=env,
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )

    def test_preseeded_stale_quota_line_does_not_trigger_failover(self) -> None:
        with tempfile.TemporaryDirectory() as markerdir:
            marker = Path(markerdir) / "worker-finished"
            result = self._run_runner(
                "HTTP 429 rate_limit_exceeded: stale error from previous model\n",
                "sleep 2\n"
                "touch \"$MARKER\"\n",
                marker,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Provider usage limit reached", result.stdout)
            self.assertTrue(marker.exists(), "Worker was killed by stale pre-seeded quota line")

    def test_newly_appended_quota_line_triggers_failover(self) -> None:
        with tempfile.TemporaryDirectory() as markerdir:
            marker = Path(markerdir) / "worker-finished"
            result = self._run_runner(
                "starting worker for current model\n",
                "echo 'HTTP 429 rate_limit_exceeded: fresh quota error'\n"
                "sleep 3\n"
                "touch \"$MARKER\"\n",
                marker,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Provider usage limit reached", result.stdout)


if __name__ == "__main__":
    unittest.main()
