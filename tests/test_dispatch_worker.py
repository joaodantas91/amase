"""TASK-180: dispatcher syntax errors must fail loudly, not hide behind FLEET_EXHAUSTED."""

import os
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from collections.abc import Sequence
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



class TestWorktreeValidation(unittest.TestCase):
    """TASK-ENG-9F6C59DA: invalid worktrees fail fast as WORKTREE_INVALID, not FLEET_EXHAUSTED."""

    def _dispatch(self, worktree: Path, tmp: Path) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["HOME"] = str(tmp)
        return subprocess.run(
            ["bash", str(DISPATCH_SCRIPT), str(worktree), "do the task"],
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )

    def _incidents(self, tmp: Path) -> str:
        incident_file = tmp / ".amase" / "engine_issues.jsonl"
        return incident_file.read_text(encoding="utf-8") if incident_file.exists() else ""

    def test_missing_worktree_fails_fast_without_fleet_exhausted(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            result = self._dispatch(tmp / "missing-worktree", tmp)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("does not exist", result.stderr)
            incidents = self._incidents(tmp)
            self.assertIn("WORKTREE_INVALID", incidents)
            self.assertNotIn("FLEET_EXHAUSTED", incidents)

    def test_nested_worktree_refused_before_dispatch(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            nested = tmp / "repo" / ".worktrees" / "TASK-01" / ".worktrees" / "TASK-01"
            nested.mkdir(parents=True)
            result = self._dispatch(nested, tmp)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("Refusing nested dispatch", result.stderr)
            incidents = self._incidents(tmp)
            self.assertIn("WORKTREE_INVALID", incidents)
            self.assertNotIn("FLEET_EXHAUSTED", incidents)

    def test_non_git_directory_refused_before_dispatch(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            plain = tmp / "not-a-repo"
            plain.mkdir()
            result = self._dispatch(plain, tmp)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("not a git repository", result.stderr)
            incidents = self._incidents(tmp)
            self.assertIn("WORKTREE_INVALID", incidents)
            self.assertNotIn("FLEET_EXHAUSTED", incidents)


class TestRunnerPipelineCapture(unittest.TestCase):
    """TASK-184: runner PID/exit status must come from timeout/runner, not tee/filter."""

    def _run_runner(
        self,
        fake_body: str,
        model: str = "opencode/fake-model",
        agy_bin: Path | None = None,
        with_stream_filter: bool = False,
        extra_env: dict[str, str] | None = None,
        models: Sequence[str] | None = None,
        init_git: bool = False,
        init_commit: str = "0",
        test_gate_exit: int | None = None,
        reject_commits: bool = False,
    ) -> tuple[subprocess.CompletedProcess[str], Path]:
        from tests.test_dispatch_failover import _extract_runner_script

        runner_src = _extract_runner_script()
        tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(tmpdir.cleanup)
        tmp = Path(tmpdir.name)
        worktree = tmp / "worktree"
        worktree.mkdir()
        (worktree / ".amase-task-prompt.txt").write_text("do the task\n", encoding="utf-8")
        init_env = dict(os.environ)
        init_env["GIT_AUTHOR_DATE"] = "2024-01-01T00:00:00Z"
        init_env["GIT_COMMITTER_DATE"] = "2024-01-01T00:00:00Z"
        if init_git:
            for cmd in (
                ["git", "init"],
                ["git", "config", "user.email", "test@example.com"],
                ["git", "config", "user.name", "Test"],
            ):
                subprocess.run(cmd, cwd=worktree, check=True, capture_output=True, env=init_env)
            (worktree / "README.md").write_text("init\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=worktree, check=True, capture_output=True, env=init_env)
            subprocess.run(["git", "commit", "-m", "init"], cwd=worktree, check=True, capture_output=True, env=init_env)
        if test_gate_exit is not None:
            gate_dir = worktree / ".amase"
            gate_dir.mkdir(exist_ok=True)
            gate = gate_dir / "test-gate.sh"
            gate.write_text(f"#!/usr/bin/env bash\nexit {int(test_gate_exit)}\n", encoding="utf-8")
            gate.chmod(gate.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        if reject_commits:
            hook = worktree / ".git" / "hooks" / "pre-commit"
            hook.parent.mkdir(parents=True, exist_ok=True)
            hook.write_text("#!/usr/bin/env bash\necho 'blocked by test hook' >&2\nexit 1\n", encoding="utf-8")
            hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        orchestrator = tmp / "orchestrator"
        (orchestrator / "scripts").mkdir(parents=True)
        if with_stream_filter:
            (orchestrator / "scripts" / "stream_filter.py").write_text(
                "import sys\n"
                "target = sys.argv[1]\n"
                "for line in sys.stdin:\n"
                "    with open(target, 'a', encoding='utf-8') as fh:\n"
                "        fh.write(line)\n",
                encoding="utf-8",
            )

        log_file = worktree / ".amase-worker.log"
        log_file.write_text("starting worker\n", encoding="utf-8")
        done_file = worktree / ".amase-done"

        fake_worker = tmp / "fake-worker"
        fake_worker.write_text("#!/usr/bin/env bash\n" + fake_body, encoding="utf-8")
        fake_worker.chmod(fake_worker.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

        runner = tmp / "runner.sh"
        runner.write_text(runner_src, encoding="utf-8")
        runner.chmod(runner.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

        env = dict(os.environ)
        env["HOME"] = str(tmp)
        if agy_bin is not None:
            env["AGY_BIN"] = str(agy_bin)
        if extra_env:
            env.update(extra_env)
        result = subprocess.run(
            [
                "bash",
                str(runner),
                str(worktree),
                str(fake_worker),
                str(log_file),
                str(done_file),
                init_commit,
                str(orchestrator),
                *(models if models is not None else [model]),
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        return result, tmp

    def test_runner_exit_124_is_classified_as_timeout(self):
        result, _ = self._run_runner("exit 124\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("outcome=timeout", result.stdout)
        self.assertIn("exit_status=124", result.stdout)
        self.assertNotIn("runner_exit_zero", result.stdout)

    def test_runner_nonzero_exit_status_is_preserved(self):
        result, _ = self._run_runner("exit 42\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("outcome=runner_exit_42", result.stdout)
        self.assertIn("exit_status=42", result.stdout)

    def test_agy_stream_filter_exit_124_is_classified_as_timeout(self):
        with tempfile.TemporaryDirectory() as bindir:
            agy = Path(bindir) / "fake-agy"
            agy.write_text("#!/usr/bin/env bash\nexit 124\n", encoding="utf-8")
            agy.chmod(agy.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            result, _ = self._run_runner(
                "exit 0\n",
                model="agy/fake-model",
                agy_bin=agy,
                with_stream_filter=True,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("outcome=timeout", result.stdout)
        self.assertIn("exit_status=124", result.stdout)
        self.assertNotIn("runner_exit_zero", result.stdout)

    def test_watchdog_kills_real_worker_not_tee_pipeline(self):
        with tempfile.TemporaryDirectory() as markerdir:
            marker = Path(markerdir) / "worker-survived"
            result, _ = self._run_runner(
                "echo 'HTTP 429 rate_limit_exceeded: fresh quota error'\n"
                "sleep 2\n"
                f"touch {shlex.quote(str(marker))}\n",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Provider usage limit reached", result.stdout)
            time.sleep(2.5)
            self.assertFalse(
                marker.exists(),
                "Watchdog only killed tee; the real worker process survived",
            )

    def test_same_second_commit_is_detected(self):
        """A commit made in the same epoch second as HEAD must still count as completion."""
        result, tmp = self._run_runner(
            "echo done > work.txt\n"
            "git add work.txt\n"
            "GIT_AUTHOR_DATE='2024-01-01T00:00:00Z' GIT_COMMITTER_DATE='2024-01-01T00:00:00Z' "
            "git commit -m 'feat: same second commit' >/dev/null\n",
            init_git=True,
            init_commit="1704067200",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("TASK COMPLETED", result.stdout)
        done_file = tmp / "worktree" / ".amase-done"
        self.assertTrue(done_file.exists())

    def test_failed_auto_commit_does_not_report_completion(self):
        """A rejected auto-commit must fail over, not touch DONE_FILE and hide FLEET_EXHAUSTED."""
        result, tmp = self._run_runner(
            "echo done > work.txt\n",
            init_git=True,
            init_commit="1704067200",
            test_gate_exit=0,
            reject_commits=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("TASK COMPLETED", result.stdout)
        self.assertIn("Auto-commit failed", result.stdout)
        self.assertFalse((tmp / "worktree" / ".amase-done").exists())
        self.assertTrue((tmp / "worktree" / ".amase-failed").exists())


class TestWorktreeInvalidGuard(unittest.TestCase):
    """TASK-ENG-9F6C59DA: invalid worktrees must fail fast as WORKTREE_INVALID,
    not burn the fleet and be misrecorded as FLEET_EXHAUSTED."""

    def _run_dispatcher(self, worktree: Path, home: Path) -> subprocess.CompletedProcess[str]:
        env = dict(os.environ)
        env["HOME"] = str(home)
        env["AMASE_GUI_TAB"] = "0"
        env.pop("DISPLAY", None)
        env.pop("WAYLAND_DISPLAY", None)
        return subprocess.run(
            ["bash", str(DISPATCH_SCRIPT), str(worktree), "implement the task"],
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
            check=False,
        )

    def _incidents(self, home: Path) -> list[dict]:
        path = home / ".amase" / "engine_issues.jsonl"
        if not path.exists():
            return []
        import json

        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def _assert_fail_fast(self, tmp: Path, worktree: Path, needle: str) -> None:
        home = tmp / "home"
        home.mkdir(parents=True, exist_ok=True)
        result = self._run_dispatcher(worktree, home)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(needle, result.stderr)
        self.assertNotIn("model-attempt", result.stderr + result.stdout)
        self.assertNotIn("FLEET_EXHAUSTED", result.stderr + result.stdout)
        reason_file = worktree.parent.parent / ".amase" / "failures" / f"{worktree.name}.reason"
        self.assertTrue(reason_file.exists(), "WORKTREE_INVALID reason file must be persisted for the loop")
        self.assertTrue(reason_file.read_text(encoding="utf-8").startswith("WORKTREE_INVALID:"))
        signatures = [i["signature"] for i in self._incidents(home)]
        self.assertIn("WORKTREE_INVALID", signatures)
        self.assertNotIn("FLEET_EXHAUSTED", signatures)

    def test_missing_worktree_fails_fast(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            worktree = tmp / "repo" / ".worktrees" / "TASK-G1"
            worktree.parent.mkdir(parents=True)
            self._assert_fail_fast(tmp, worktree, "does not exist")

    def test_nested_worktree_is_refused(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            worktree = tmp / "repo" / ".worktrees" / "TASK-G2" / ".worktrees" / "TASK-G2"
            worktree.mkdir(parents=True)
            self._assert_fail_fast(tmp, worktree, "nested dispatch")

    def test_non_git_worktree_is_refused(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            worktree = tmp / "repo" / ".worktrees" / "TASK-G3"
            worktree.mkdir(parents=True)
            self._assert_fail_fast(tmp, worktree, "not a valid git work tree")

    def test_valid_worktree_passes_guard(self):
        """Non-vacuous control: a valid single-level git worktree must NOT be rejected."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            worktree = tmp / "repo" / ".worktrees" / "TASK-G4"
            worktree.mkdir(parents=True)
            for cmd in (
                ["git", "init"],
                ["git", "config", "user.email", "t@example.com"],
                ["git", "config", "user.name", "T"],
                ["git", "commit", "--allow-empty", "-m", "init"],
            ):
                subprocess.run(cmd, cwd=worktree, check=True, capture_output=True)
            home = tmp / "home"
            home.mkdir()
            result = self._run_dispatcher(worktree, home)
            self.assertNotEqual(result.returncode, 2, result.stderr)
            self.assertIn("No project config", result.stderr)
            self.assertNotIn("WORKTREE_INVALID", self._incidents(home))


class TestRunnerSettledWorktreeGuard(TestRunnerPipelineCapture):
    """TASK-ENG-9F6C59DA: settlement can remove and recreate the worktree
    mid-fleet (observed live: attempts died instantly with uv_cwd ENOENT,
    commit detection broke, and the rest of the fleet burned into a false
    FLEET_EXHAUSTED for an already-settled task)."""

    FIXED_DATES = "GIT_AUTHOR_DATE='2024-01-01T00:00:00Z' GIT_COMMITTER_DATE='2024-01-01T00:00:00Z'"

    def test_runner_stops_quietly_when_worktree_removed_mid_attempt(self):
        result, _ = self._run_runner(
            'wt="$(pwd)"\nrm -rf "$wt"\nexit 1\n',
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Worktree removed during attempt", result.stdout)
        self.assertNotIn("FLEET_EXHAUSTED", result.stdout)
        self.assertNotIn("Failing over", result.stdout)

    def test_runner_reanchors_recreated_worktree_for_next_attempt(self):
        """A recreated worktree (new inode, same HEAD hash) must not be
        reported as completion, must not hide the prompt, and the next model
        must actually run instead of dying on a stale cwd."""
        recreated_body = (
            'd="$(dirname "$0")"\n'
            'if [[ -f "$d/recreated" ]]; then touch "$d/second-ran"; exit 0; fi\n'
            'touch "$d/recreated"\n'
            'wt="$(pwd)"\n'
            'rm -rf "$wt"\n'
            'mkdir "$wt"\n'
            'cd "$wt"\n'
            "git init -q\n"
            "git config user.email test@example.com\n"
            "git config user.name Test\n"
            "printf 'init\\n' > README.md\n"
            "git add README.md\n"
            f"{self.FIXED_DATES} git commit -q -m init\n"
        )
        result, tmp = self._run_runner(
            recreated_body,
            models=["opencode/first-model", "opencode/second-model"],
            init_git=True,
            # INIT_COMMIT above any real timestamp so the recreated repo's
            # same-hash HEAD is not mistaken for a fresh completion commit.
            init_commit="4102444800",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((tmp / "second-ran").exists(), "second model never ran")
        self.assertIn("starting model: opencode/second-model", result.stdout)
        self.assertNotIn("process.cwd failed", result.stdout)
        self.assertNotIn("cli process failed", result.stdout)
        self.assertNotIn("TASK COMPLETED", result.stdout)
        self.assertNotIn("FLEET_EXHAUSTED", result.stdout)

    def test_recreated_worktree_gets_prompt_restored(self):
        recreated_body = (
            'd="$(dirname "$0")"\n'
            'if [[ -f "$d/recreated" ]]; then\n'
            '  [[ -s .amase-task-prompt.txt ]] && touch "$d/prompt-restored"\n'
            "  exit 0\n"
            "fi\n"
            'touch "$d/recreated"\n'
            'mkdir -p "$d/orchestrator/.amase/task-prompts"\n'
            'cp "$(pwd)/.amase-task-prompt.txt" "$d/orchestrator/.amase/task-prompts/worktree.txt"\n'
            'wt="$(pwd)"\n'
            'rm -rf "$wt"\n'
            'mkdir "$wt"\n'
            'cd "$wt"\n'
            "git init -q\n"
            "git config user.email test@example.com\n"
            "git config user.name Test\n"
            "printf 'init\\n' > README.md\n"
            "git add README.md\n"
            f"{self.FIXED_DATES} git commit -q -m init\n"
            '[[ -s .amase-task-prompt.txt ]] && touch "$d/prompt-restored"\n'
        )
        result, tmp = self._run_runner(
            recreated_body,
            models=["opencode/first-model", "opencode/second-model"],
            init_git=True,
            init_commit="4102444800",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((tmp / "prompt-restored").exists(), "prompt was not restored after worktree recreation")
        self.assertNotIn("FLEET_EXHAUSTED", result.stdout)


class TestDispatcherWatchdogSettledWorktree(unittest.TestCase):
    """The coordinator watchdog must exit gracefully when the worktree is
    removed (settled/recovered) mid-run, not report a failure."""

    def test_watchdog_stops_gracefully_when_worktree_vanishes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            wt = tmp / "repo" / ".worktrees" / "TASK-GW"
            wt.mkdir(parents=True)
            for cmd in (
                ["git", "init"],
                ["git", "config", "user.email", "t@example.com"],
                ["git", "config", "user.name", "T"],
                ["git", "commit", "--allow-empty", "-m", "init"],
            ):
                subprocess.run(cmd, cwd=wt, check=True, capture_output=True)

            mock_opencode = tmp / "mock-opencode"
            mock_opencode.write_text(
                "#!/usr/bin/env bash\n"
                'rm -rf "$(dirname "$0")/repo/.worktrees/TASK-GW"\n'
                "exit 0\n",
                encoding="utf-8",
            )
            mock_opencode.chmod(mock_opencode.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

            env = dict(os.environ)
            env["HOME"] = str(tmp)
            env["AMASE_GUI_TAB"] = "0"
            env["OPENCODE_BIN"] = str(mock_opencode)
            result = subprocess.run(
                ["bash", str(DISPATCH_SCRIPT), str(wt), "implement the task", "opencode/mock-model"],
                capture_output=True,
                text=True,
                env=env,
                timeout=30,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("Stopping watchdog", result.stdout)
            self.assertFalse((tmp / "repo" / ".amase" / "failures").exists())


if __name__ == "__main__":
    unittest.main()
