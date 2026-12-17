"""Unit tests for scripts/run-task.sh retry feedback and auto-split wiring."""

import glob
import json
import os
import shutil
import subprocess
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN_TASK = os.path.join(REPO_ROOT, "scripts", "run-task.sh")


class TestRunTaskRetryAndSplit(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="amase-run-task-test-")
        self.repo_dir = os.path.join(self.tmpdir, "repo")
        self.home_dir = os.path.join(self.tmpdir, "home")
        os.makedirs(self.repo_dir)
        os.makedirs(self.home_dir)
        subprocess.run(["git", "init", "-b", "main"], cwd=self.repo_dir, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "config", "user.name", "Test"], cwd=self.repo_dir, check=True)
        with open(os.path.join(self.repo_dir, "README.md"), "w", encoding="utf-8") as f:
            f.write("test\n")
        subprocess.run(["git", "add", "README.md"], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=self.repo_dir, check=True, capture_output=True)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _env(self):
        env = os.environ.copy()
        env["HOME"] = self.home_dir
        return env

    def test_is_executable_and_valid_bash(self):
        self.assertTrue(os.access(RUN_TASK, os.X_OK))
        res = subprocess.run(["bash", "-n", RUN_TASK], capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_retry_failure_output_injected_into_rules_and_feedback_file(self):
        res = subprocess.run(
            [
                RUN_TASK,
                "--repo",
                self.repo_dir,
                "--task",
                "TASK-99",
                "--failure-output",
                "AssertionError: expected 200 got 500",
            ],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        wt = os.path.join(self.repo_dir, ".worktrees", "TASK-99")
        feedback_file = os.path.join(wt, ".amase-retry-feedback.txt")
        rules_file = os.path.join(wt, ".amase-rules.md")
        self.assertTrue(os.path.isfile(feedback_file))
        self.assertTrue(os.path.isfile(rules_file))

        with open(feedback_file, "r", encoding="utf-8") as f:
            self.assertIn("AssertionError: expected 200 got 500", f.read())
        with open(rules_file, "r", encoding="utf-8") as f:
            rules = f.read()
        self.assertIn("PREVIOUS ATTEMPT FAILURE FEEDBACK", rules)
        self.assertIn("AssertionError: expected 200 got 500", rules)

    def test_stale_worktree_failure_log_persisted_across_retry(self):
        # First run creates worktree
        first = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-98"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)

        wt = os.path.join(self.repo_dir, ".worktrees", "TASK-98")
        with open(os.path.join(wt, ".amase-worker.log"), "w", encoding="utf-8") as f:
            f.write("line1\nTypeError: boom in handler\n")
        with open(os.path.join(wt, ".amase-failed"), "w", encoding="utf-8") as f:
            f.write("")

        # Second run should capture stale failure log before pruning and inject it
        second = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-98"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        temp_fail_dir = os.path.join(self.repo_dir, ".amase", "failures")
        self.assertTrue(os.path.isfile(os.path.join(temp_fail_dir, "TASK-98.log")))
        self.assertTrue(os.path.isfile(os.path.join(temp_fail_dir, "TASK-98.count")))
        preserved = glob.glob(os.path.join(self.repo_dir, ".amase", "recovered-worktrees", "TASK-98-*"))
        self.assertEqual(len(preserved), 1)
        with open(os.path.join(preserved[0], ".amase-worker.log"), encoding="utf-8") as f:
            self.assertIn("TypeError: boom in handler", f.read())
        repo_fail_dir = os.path.join(REPO_ROOT, ".amase", "failures")
        self.assertFalse(os.path.exists(os.path.join(repo_fail_dir, "TASK-98.log")))
        self.assertFalse(os.path.exists(os.path.join(repo_fail_dir, "TASK-98.count")))
        with open(os.path.join(wt, ".amase-rules.md"), "r", encoding="utf-8") as f:
            self.assertIn("TypeError: boom in handler", f.read())

    def test_cancelled_task_does_not_auto_split_or_create_worktree(self):
        failure_dir = os.path.join(self.repo_dir, ".amase", "failures")
        os.makedirs(failure_dir, exist_ok=True)
        with open(os.path.join(failure_dir, "TASK-97.cancelled"), "w", encoding="utf-8") as f:
            f.write("")
        retro_dir = os.path.join(self.home_dir, ".amase")
        os.makedirs(retro_dir, exist_ok=True)
        with open(os.path.join(retro_dir, "retrospectives.jsonl"), "w", encoding="utf-8") as f:
            for idx in range(2):
                f.write(
                    json.dumps(
                        {
                            "project": os.path.abspath(self.repo_dir),
                            "task_id": "TASK-97",
                            "failure_signature": "COMPILER_ERROR",
                            "reason": f"Build failed attempt {idx + 1}",
                        }
                    )
                    + "\n"
                )

        res = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-97"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("cancelled", res.stdout)
        self.assertNotIn("Auto-splitting", res.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.repo_dir, ".worktrees", "TASK-97")))

    def test_existing_task_branch_is_preserved_before_new_worktree(self):
        subprocess.run(["git", "checkout", "-b", "feature/TASK-96"], cwd=self.repo_dir, check=True, capture_output=True)
        with open(os.path.join(self.repo_dir, "attempt.py"), "w", encoding="utf-8") as f:
            f.write("attempt = 'keep'\n")
        subprocess.run(["git", "add", "attempt.py"], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "commit", "-m", "preserve old attempt"], cwd=self.repo_dir, check=True, capture_output=True)
        old_commit = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=self.repo_dir,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        subprocess.run(["git", "checkout", "main"], cwd=self.repo_dir, check=True, capture_output=True)

        res = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-96"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        preserved_branches = subprocess.run(
            ["git", "branch", "--list", "recovered/TASK-96/stale-*"],
            cwd=self.repo_dir,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.splitlines()
        self.assertEqual(len(preserved_branches), 1)
        branch = preserved_branches[0].strip()
        self.assertEqual(
            subprocess.run(
                ["git", "rev-parse", branch],
                cwd=self.repo_dir,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip(),
            old_commit,
        )
        self.assertEqual(
            subprocess.run(
                ["git", "-C", os.path.join(self.repo_dir, ".worktrees", "TASK-96"), "branch", "--show-current"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip(),
            "feature/TASK-96",
        )

    def test_repeated_failure_in_retrospectives_invokes_pm_split(self):
        retro_dir = os.path.join(self.home_dir, ".amase")
        os.makedirs(retro_dir, exist_ok=True)
        retro_path = os.path.join(retro_dir, "retrospectives.jsonl")
        with open(retro_path, "w", encoding="utf-8") as f:
            for idx in range(2):
                f.write(
                    json.dumps(
                        {
                            "project": os.path.abspath(self.repo_dir),
                            "task_id": "TASK-97",
                            "failure_signature": "COMPILER_ERROR",
                            "reason": f"Build failed attempt {idx + 1}",
                        }
                    )
                    + "\n"
                )

        res = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-97"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("Auto-splitting via scripts/pm.py --split", res.stdout)
        with open(os.path.join(self.repo_dir, ".worktrees", "TASK-97", ".amase-rules.md"), "r", encoding="utf-8") as f:
            self.assertIn("Build failed attempt 2", f.read())

    def test_persisted_failure_reason_file_surfaced_on_retry(self):
        fail_dir = os.path.join(self.repo_dir, ".amase", "failures")
        os.makedirs(fail_dir, exist_ok=True)
        with open(os.path.join(fail_dir, "TASK-96.reason"), "w", encoding="utf-8") as f:
            f.write("Test gate failed in worktree: AssertionError: expected 1 got 2\n")
        with open(os.path.join(fail_dir, "TASK-96.log"), "w", encoding="utf-8") as f:
            f.write("Traceback...\nAssertionError: expected 1 got 2\n")

        res = subprocess.run(
            [
                RUN_TASK,
                "--repo",
                self.repo_dir,
                "--task",
                "TASK-96",
                "--failure-output",
                os.path.join(fail_dir, "TASK-96.log"),
                "--retry-count",
                "1",
            ],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        wt = os.path.join(self.repo_dir, ".worktrees", "TASK-96")
        with open(os.path.join(wt, ".amase-retry-feedback.txt"), "r", encoding="utf-8") as f:
            feedback = f.read()
        self.assertIn("Failure reason: Test gate failed in worktree: AssertionError: expected 1 got 2", feedback)
        with open(os.path.join(wt, ".amase-rules.md"), "r", encoding="utf-8") as f:
            rules = f.read()
        self.assertIn("Test gate failed in worktree: AssertionError: expected 1 got 2", rules)

    def test_non_ui_task_excludes_ui_ux_pro_max_skill(self):
        with open(os.path.join(self.repo_dir, "BACKLOG.md"), "w", encoding="utf-8") as f:
            f.write(
                "# Backlog\n\n"
                "- [ ] **TASK-95: Refactor database query builder**\n"
                "  - **Goal:** Simplify SQL query builder helpers in scripts/db.py.\n"
                "  - **Files:** `scripts/db.py`\n"
                "  - **Criteria:** `python3 -m unittest`\n"
            )
        subprocess.run(["git", "add", "BACKLOG.md"], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "commit", "-m", "add backlog"], cwd=self.repo_dir, check=True, capture_output=True)

        res = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-95"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        wt_skills = os.path.join(self.repo_dir, ".worktrees", "TASK-95", ".agents", "skills")
        self.assertTrue(os.path.isdir(os.path.join(wt_skills, "caveman")))
        self.assertTrue(os.path.isdir(os.path.join(wt_skills, "ponytail")))
        self.assertFalse(os.path.exists(os.path.join(wt_skills, "ui-ux-pro-max")))

    def test_ui_task_from_backlog_or_id_includes_ui_ux_pro_max_skill(self):
        with open(os.path.join(self.repo_dir, "BACKLOG.md"), "w", encoding="utf-8") as f:
            f.write(
                "# Backlog\n\n"
                "- [ ] **TASK-94: Build login button component**\n"
                "  - **Goal:** Add accessible button styles in `src/Button.tsx`.\n"
                "  - **Files:** `src/Button.tsx`\n"
                "  - **Criteria:** `npm test`\n"
            )
        subprocess.run(["git", "add", "BACKLOG.md"], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "commit", "-m", "add ui backlog"], cwd=self.repo_dir, check=True, capture_output=True)

        res_backlog = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-94"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res_backlog.returncode, 0, res_backlog.stdout + res_backlog.stderr)
        wt_skills_94 = os.path.join(self.repo_dir, ".worktrees", "TASK-94", ".agents", "skills")
        self.assertTrue(os.path.isdir(os.path.join(wt_skills_94, "ui-ux-pro-max")))
        self.assertTrue(os.path.isdir(os.path.join(wt_skills_94, "caveman")))

        res_id = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-UI-01"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res_id.returncode, 0, res_id.stdout + res_id.stderr)
        wt_skills_ui = os.path.join(self.repo_dir, ".worktrees", "TASK-UI-01", ".agents", "skills")
        self.assertTrue(os.path.isdir(os.path.join(wt_skills_ui, "ui-ux-pro-max")))

    def _create_worktree(self, task_id):
        res = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", task_id],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        wt = os.path.join(self.repo_dir, ".worktrees", task_id)
        self.assertTrue(os.path.isdir(wt))
        return wt

    def _git_in_worktree(self, wt, *args):
        return subprocess.run(
            ["git", *args],
            cwd=wt,
            capture_output=True,
            text=True,
            check=False,
        )

    def _stage_in_worktree(self, wt, relpath, content, force=False):
        target = os.path.join(wt, relpath)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(content)
        cmd = ["add"]
        if force:
            cmd.append("-f")
        cmd.append(relpath)
        staged = self._git_in_worktree(wt, *cmd)
        self.assertEqual(staged.returncode, 0, staged.stdout + staged.stderr)

    def test_legacy_hook_blocks_env_files(self):
        wt = self._create_worktree("TASK-89")
        self._stage_in_worktree(wt, ".env", "API_KEY=secret\n", force=True)
        blocked = self._git_in_worktree(wt, "commit", "-m", "stage env")
        self.assertNotEqual(blocked.returncode, 0, blocked.stdout + blocked.stderr)
        self.assertIn("BLOCKED", blocked.stderr)
        self.assertIn(".env", blocked.stderr)

        self._git_in_worktree(wt, "reset", "HEAD", ".env")
        self._stage_in_worktree(wt, ".env.production", "API_KEY=secret\n", force=True)
        blocked_variant = self._git_in_worktree(wt, "commit", "-m", "stage env variant")
        self.assertNotEqual(blocked_variant.returncode, 0, blocked_variant.stdout + blocked_variant.stderr)
        self.assertIn("BLOCKED", blocked_variant.stderr)

    def test_legacy_hook_blocks_type_bypasses_including_svelte(self):
        wt = self._create_worktree("TASK-88")
        self._stage_in_worktree(wt, "src/App.svelte", "<script>const x = getX() as any;</script>\n")
        blocked_as_any = self._git_in_worktree(wt, "commit", "-m", "stage as any")
        self.assertNotEqual(blocked_as_any.returncode, 0, blocked_as_any.stdout + blocked_as_any.stderr)
        self.assertIn("BLOCKED", blocked_as_any.stderr)

        self._git_in_worktree(wt, "reset", "HEAD")
        self._stage_in_worktree(wt, "src/View.svelte", "<!-- @ts-ignore -->\n<p>x</p>\n")
        blocked_ts_ignore = self._git_in_worktree(wt, "commit", "-m", "stage ts-ignore")
        self.assertNotEqual(blocked_ts_ignore.returncode, 0, blocked_ts_ignore.stdout + blocked_ts_ignore.stderr)
        self.assertIn("BLOCKED", blocked_ts_ignore.stderr)

    def test_legacy_hook_allows_clean_staged_file(self):
        wt = self._create_worktree("TASK-87")
        self._stage_in_worktree(wt, "src/clean.ts", "export const answer: number = 42;\n")
        committed = self._git_in_worktree(wt, "commit", "-m", "clean change")
        self.assertEqual(committed.returncode, 0, committed.stdout + committed.stderr)

    def test_legacy_hook_blocks_large_diff_with_type_bypass(self):
        wt = self._create_worktree("TASK-86")
        lines = ["const x = y as any;"] + [f"const v{i} = {i};" for i in range(20000)]
        self._stage_in_worktree(wt, "src/large.ts", "\n".join(lines) + "\n")
        blocked = self._git_in_worktree(wt, "commit", "-m", "large diff with bypass")
        self.assertNotEqual(blocked.returncode, 0, blocked.stdout + blocked.stderr)
        self.assertIn("BLOCKED", blocked.stderr)

    def test_legacy_hook_blocks_large_diff_with_bypass_at_end(self):
        wt = self._create_worktree("TASK-81")
        lines = [f"const v{i} = {i};" for i in range(20000)]
        lines.append("const x = y as  any;")
        self._stage_in_worktree(wt, "src/large-end.ts", "\n".join(lines) + "\n")
        blocked = self._git_in_worktree(wt, "commit", "-m", "large diff with bypass at end")
        self.assertNotEqual(blocked.returncode, 0, blocked.stdout + blocked.stderr)
        self.assertIn("BLOCKED", blocked.stderr)

    def test_legacy_hook_blocks_large_diff_with_ts_ignore_at_end(self):
        wt = self._create_worktree("TASK-80")
        lines = [f"const v{i} = {i};" for i in range(20000)]
        lines.append("// @ts-ignore")
        self._stage_in_worktree(wt, "src/large-ignore.ts", "\n".join(lines) + "\n")
        blocked = self._git_in_worktree(wt, "commit", "-m", "large diff with ts-ignore at end")
        self.assertNotEqual(blocked.returncode, 0, blocked.stdout + blocked.stderr)
        self.assertIn("BLOCKED", blocked.stderr)

    def test_legacy_hook_blocks_whitespace_variant_of_as_any(self):
        wt = self._create_worktree("TASK-85")
        self._stage_in_worktree(wt, "src/space.ts", "const value = readValue() as  any;\n")
        blocked = self._git_in_worktree(wt, "commit", "-m", "as  any")
        self.assertNotEqual(blocked.returncode, 0, blocked.stdout + blocked.stderr)
        self.assertIn("BLOCKED", blocked.stderr)

    def test_legacy_hook_allows_has_any_false_positive(self):
        wt = self._create_worktree("TASK-84")
        self._stage_in_worktree(wt, "src/word.ts", "const msg = 'has any value';\n")
        committed = self._git_in_worktree(wt, "commit", "-m", "has any")
        self.assertEqual(committed.returncode, 0, committed.stdout + committed.stderr)

    def test_legacy_hook_scans_additional_extensions(self):
        wt = self._create_worktree("TASK-83")
        self._stage_in_worktree(wt, "src/mod.mts", "export const x = getX() as any;\n")
        blocked = self._git_in_worktree(wt, "commit", "-m", "mts bypass")
        self.assertNotEqual(blocked.returncode, 0, blocked.stdout + blocked.stderr)
        self.assertIn("BLOCKED", blocked.stderr)

    def test_legacy_hook_blocks_deletion_of_red_zone_files(self):
        wt = self._create_worktree("TASK-82")
        for relpath in (".amase/scope.md", "package.json", ".env"):
            self._stage_in_worktree(wt, relpath, "protected\n", force=True)
            baseline = self._git_in_worktree(wt, "commit", "--no-verify", "-m", f"baseline {relpath}")
            self.assertEqual(baseline.returncode, 0, baseline.stdout + baseline.stderr)
            removed = self._git_in_worktree(wt, "rm", "-q", relpath)
            self.assertEqual(removed.returncode, 0, removed.stdout + removed.stderr)
            blocked = self._git_in_worktree(wt, "commit", "-m", f"delete {relpath}")
            self.assertNotEqual(blocked.returncode, 0, blocked.stdout + blocked.stderr)
            self.assertIn("BLOCKED", blocked.stderr)
            self.assertIn(relpath, blocked.stderr)
            reset = self._git_in_worktree(wt, "reset", "--hard", "-q", "HEAD")
            self.assertEqual(reset.returncode, 0, reset.stdout + reset.stderr)

    def test_deduplicates_existing_worktree_skills_dir(self):
        caveman_dir = os.path.join(self.repo_dir, "skills", "caveman")
        os.makedirs(caveman_dir, exist_ok=True)
        with open(os.path.join(caveman_dir, "SKILL.md"), "w", encoding="utf-8") as f:
            f.write("# local caveman\n")
        subprocess.run(["git", "add", "skills"], cwd=self.repo_dir, check=True)
        subprocess.run(["git", "commit", "-m", "add local caveman skill"], cwd=self.repo_dir, check=True, capture_output=True)

        res = subprocess.run(
            [RUN_TASK, "--repo", self.repo_dir, "--task", "TASK-93"],
            env=self._env(),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        wt = os.path.join(self.repo_dir, ".worktrees", "TASK-93")
        self.assertTrue(os.path.isfile(os.path.join(wt, "skills", "caveman", "SKILL.md")))
        self.assertFalse(os.path.exists(os.path.join(wt, ".agents", "skills", "caveman")))
        self.assertTrue(os.path.isdir(os.path.join(wt, ".agents", "skills", "ponytail")))
        self.assertFalse(os.path.exists(os.path.join(wt, ".agents", "skills", "ui-ux-pro-max")))


if __name__ == "__main__":
    unittest.main()
