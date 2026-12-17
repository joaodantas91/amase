import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import pm


class TestProjectManager(unittest.TestCase):
    def test_persona_file_exists_and_under_3kb(self):
        persona_path = os.path.join(REPO_ROOT, "personas", "pm.md")
        self.assertTrue(os.path.exists(persona_path))
        size = os.path.getsize(persona_path)
        self.assertLessEqual(size, 3072)
        with open(persona_path, "r") as f:
            content = f.read()
        self.assertIn("Project Manager", content)
        self.assertIn("TASK-XX", content)

    def test_next_task_number(self):
        backlog = textwrap.dedent("""
        - [x] **TASK-09: Older task**
        - [ ] **TASK-91: Current task**
        - [ ] **TASK-SEC-01: Security task**
        """).strip()
        self.assertEqual(pm.next_task_number(backlog), 92)
        self.assertEqual(pm.next_task_number(""), 1)

    def test_build_decomposition_prompt_includes_inputs_and_git_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            scope_path = os.path.join(tmpdir, "scope.md")
            with open(backlog_path, "w") as f:
                f.write("- [x] **TASK-10: Bootstrap CLI**\n")
            with open(scope_path, "w") as f:
                f.write("Allowed: scripts/\nForbidden: paid models\n")

            mock_files = ["amase", "scripts/pm.py", "tests/test_pm.py"]
            with patch("pm.scout.list_repo_files", return_value=mock_files) as mock_ls:
                prompt = pm.build_decomposition_prompt(
                    objective="Add webhook retry support",
                    backlog_path=backlog_path,
                    scope_path=scope_path,
                    status_input="Project Type: python\nWorking Tree: Clean",
                    repo_dir=tmpdir,
                )

            mock_ls.assert_called_once_with(repo_dir=tmpdir, limit=40)
            self.assertIn("Add webhook retry support", prompt)
            self.assertIn("TASK-11", prompt)
            self.assertIn("Allowed: scripts/", prompt)
            self.assertIn("Working Tree: Clean", prompt)
            self.assertIn("scripts/pm.py", prompt)
            self.assertIn("Bootstrap CLI", prompt)

    def test_sanitize_decomposed_tasks_dedupes_reassigns_without_three_cap(self):
        backlog = textwrap.dedent("""
        - [x] **TASK-05: Existing Auth Token Validator**
        - [ ] **TASK-06: Pending Rate Limiter Middleware**
        """).strip()
        raw_output = textwrap.dedent("""
        Here are the tasks:
        - [ ] **TASK-05: Existing Auth Token Validator**
          - **Goal:** Duplicate completed task.
          - **Files:** scripts/auth.py
          - **Criteria:** pytest passes

        - [ ] **TASK-XX: Add Webhook Retry Backoff**
          - **Goal:** Retry failed webhooks with exponential backoff.
          - **Files:** scripts/webhook.py
          - **Criteria:** python3 -m unittest tests/test_webhook.py

        - [ ] **TASK-06: Add Webhook Dead-Letter Queue**
          - **Goal:** Persist exhausted webhooks for inspection.
          - **Files:** scripts/dlq.py
          - **Criteria:** python3 -m unittest tests/test_dlq.py

        - [ ] **TASK-08: Add Webhook Metrics Counter**
          - **Goal:** Track retry counts in telemetry.
          - **Files:** scripts/telemetry.py
          - **Criteria:** python3 -m unittest tests/test_telemetry.py

        - [ ] **TASK-09: Fourth Extra Task Should Be Kept**
          - **Goal:** Should be returned now that max_tasks=3 cap is removed.
          - **Files:** scripts/extra.py
          - **Criteria:** exit 0
        """).strip()

        tasks = pm.sanitize_decomposed_tasks(raw_output, backlog_text=backlog)
        self.assertEqual(len(tasks), 4)
        self.assertIn("**TASK-07: Add Webhook Retry Backoff**", tasks[0])
        self.assertIn("**TASK-08: Add Webhook Dead-Letter Queue**", tasks[1])
        self.assertIn("**TASK-09: Add Webhook Metrics Counter**", tasks[2])
        self.assertIn("**TASK-10: Fourth Extra Task Should Be Kept**", tasks[3])
        self.assertNotIn("Existing Auth Token Validator", "\n".join(tasks))

    def test_decompose_objective_uses_fleet_and_records_telemetry(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            scope_path = os.path.join(tmpdir, "scope.md")
            with open(backlog_path, "w") as f:
                f.write("- [x] **TASK-01: Init**\n")
            with open(scope_path, "w") as f:
                f.write("Allowed: scripts/\n")

            llm_reply = textwrap.dedent("""
            - [ ] **TASK-02: Add PM CLI Flag**
              - **Goal:** Support dry-run mode cleanly.
              - **Files:** scripts/pm.py, tests/test_pm.py
              - **Criteria:** python3 -m unittest tests/test_pm.py
            """).strip()

            with patch("pm.scout.list_repo_files", return_value=["scripts/pm.py"]), \
                 patch("pm.query_fleet", return_value=llm_reply) as mock_fleet, \
                 patch("pm.get_last_usage", return_value={"model": "scout-fleet", "tokens_in": 120, "tokens_out": 45}), \
                 patch("pm.record_telemetry") as mock_telemetry:
                result = pm.decompose_objective(
                    objective="Support dry-run mode",
                    backlog_path=backlog_path,
                    scope_path=scope_path,
                    status_input="Working Tree: Clean",
                    repo_dir=tmpdir,
                )

            mock_fleet.assert_called_once()
            self.assertIn("**TASK-02: Add PM CLI Flag**", result)
            mock_telemetry.assert_called_once()
            self.assertEqual(mock_telemetry.call_args.kwargs["role"], "pm")

    def test_cli_help_and_dry_run(self):
        pm_script = os.path.join(SCRIPTS_DIR, "pm.py")
        help_res = subprocess.run(
            [sys.executable, pm_script, "--help"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(help_res.returncode, 0)
        for flag in ("--objective", "--backlog", "--scope", "--status", "--remove", "--split", "--dry-run"):
            self.assertIn(flag, help_res.stdout)

        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog_path, "w") as f:
                f.write("- [x] **TASK-41: Existing task**\n")
            dry_res = subprocess.run(
                [
                    sys.executable, pm_script,
                    "--objective", "Add status JSON output",
                    "--backlog", backlog_path,
                    "--repo", REPO_ROOT,
                    "--dry-run",
                ],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(dry_res.returncode, 0)
            self.assertIn("- [ ] **TASK-42: Add status JSON output**", dry_res.stdout)
            self.assertIn("- **Goal:**", dry_res.stdout)
            self.assertIn("- **Files:**", dry_res.stdout)
            self.assertIn("- **Criteria:**", dry_res.stdout)
            # Dry-run must not mutate BACKLOG.md
            with open(backlog_path, "r") as f:
                self.assertEqual(f.read(), "- [x] **TASK-41: Existing task**\n")

    def test_validate_task_block_rejects_empty_truncated_and_unbalanced_quotes(self):
        valid_block = textwrap.dedent("""
        - [ ] **TASK-10: Add PM validation**
          - **Goal:** Don't allow broken user's tasks into backlog.
          - **Files:** scripts/pm.py, tests/test_pm.py
          - **Criteria:** python3 -m unittest discover -s tests -p "test_pm.py"
        """).strip()
        ok, reason = pm.validate_task_block(valid_block)
        self.assertTrue(ok, msg=reason)

        invalid_cases = [
            ("empty Criteria", "- [ ] **TASK-10: T**\n  - **Goal:** G\n  - **Criteria:**   "),
            ("missing Criteria", "- [ ] **TASK-10: T**\n  - **Goal:** G\n  - **Files:** a.py"),
            ("truncated ellipsis", "- [ ] **TASK-10: T**\n  - **Criteria:** python3 -m unittest ..."),
            ("truncated unicode ellipsis", "- [ ] **TASK-10: T**\n  - **Criteria:** pytest tests/…"),
            ("truncated trailing operator", "- [ ] **TASK-10: T**\n  - **Criteria:** pytest &&"),
            ("unbalanced double quote", '- [ ] **TASK-10: T**\n  - **Criteria:** python3 -m unittest -p "test_pm.py'),
            ("unbalanced single quote", "- [ ] **TASK-10: T**\n  - **Criteria:** python3 -c 'print(1)"),
            ("unbalanced backtick", "- [ ] **TASK-10: T**\n  - **Criteria:** `pytest tests/test_pm.py"),
            ("exceeds max 2 files", "- [ ] **TASK-10: T**\n  - **Goal:** G\n  - **Files:** a.py, b.py, c.py\n  - **Criteria:** exit 0"),
        ]
        for label, block in invalid_cases:
            with self.subTest(label=label):
                ok, reason = pm.validate_task_block(block)
                self.assertFalse(ok)
                self.assertTrue(reason)

    def test_sanitize_filters_invalid_and_append_blocks_invalid_pre_write(self):
        raw_output = textwrap.dedent("""
        - [ ] **TASK-02: Truncated Task**
          - **Goal:** Should be dropped.
          - **Files:** scripts/pm.py
          - **Criteria:** python3 -m unittest ...

        - [ ] **TASK-03: Unbalanced Quote Task**
          - **Goal:** Should also be dropped.
          - **Files:** scripts/pm.py
          - **Criteria:** python3 -m unittest -p "test_pm.py

        - [ ] **TASK-04: Valid Task**
          - **Goal:** Should be kept.
          - **Files:** scripts/pm.py
          - **Criteria:** python3 -m unittest tests/test_pm.py
        """).strip()
        tasks = pm.sanitize_decomposed_tasks(raw_output, backlog_text="- [x] **TASK-01: Init**\n")
        self.assertEqual(len(tasks), 1)
        self.assertIn("**TASK-04: Valid Task**", tasks[0])

        too_many_files = textwrap.dedent("""
        - [ ] **TASK-02: Too Many Files**
          - **Goal:** Violates 2-file atomicity guard.
          - **Files:** scripts/a.py, scripts/b.py, scripts/c.py
          - **Criteria:** exit 0

        - [ ] **TASK-03: Atomic Two Files**
          - **Goal:** Fits 2-file atomicity guard.
          - **Files:** scripts/a.py, tests/test_a.py
          - **Criteria:** exit 0
        """).strip()
        filtered = pm.sanitize_decomposed_tasks(too_many_files, backlog_text="- [x] **TASK-01: Init**\n")
        self.assertEqual(len(filtered), 1)
        self.assertIn("**TASK-03: Atomic Two Files**", filtered[0])

        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            original = "- [x] **TASK-01: Init**\n"
            with open(backlog_path, "w") as f:
                f.write(original)

            bad_output = "- [ ] **TASK-02: Bad**\n  - **Criteria:** pytest..."
            with patch("pm.decompose_objective", return_value=bad_output):
                rc = pm.main(["--objective", "Bad task", "--backlog", backlog_path, "--append"])
            self.assertEqual(rc, 1)
            with open(backlog_path, "r") as f:
                self.assertEqual(f.read(), original)

    def test_remove_pending_task_cli_and_guards(self):
        pm_script = os.path.join(SCRIPTS_DIR, "pm.py")
        initial_backlog = textwrap.dedent("""\
        # Backlog

        - [x] **TASK-01: Completed task**
          - **Goal:** Already done.
          - **Files:** scripts/pm.py
          - **Criteria:** exit 0

        - [ ] **TASK-02: Pending task to remove**
          - **Goal:** Remove this one.
          - **Files:** scripts/pm.py
          - **Criteria:** exit 0

        - [ ] **TASK-03: Remaining pending task**
          - **Goal:** Keep this one.
          - **Files:** tests/test_pm.py
          - **Criteria:** exit 0
        """)

        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog_path, "w") as f:
                f.write(initial_backlog)

            # Dry-run should succeed without modifying file
            dry_res = subprocess.run(
                [sys.executable, pm_script, "--backlog", backlog_path, "--remove", "TASK-02", "--dry-run"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(dry_res.returncode, 0)
            with open(backlog_path, "r") as f:
                self.assertIn("TASK-02: Pending task to remove", f.read())

            # Remove pending TASK-02
            rm_res = subprocess.run(
                [sys.executable, pm_script, "--backlog", backlog_path, "--remove", "TASK-02"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(rm_res.returncode, 0)
            with open(backlog_path, "r") as f:
                updated = f.read()
            self.assertNotIn("TASK-02", updated)
            self.assertIn("TASK-01: Completed task", updated)
            self.assertIn("TASK-03: Remaining pending task", updated)

            # Refuse removing completed TASK-01
            done_res = subprocess.run(
                [sys.executable, pm_script, "--backlog", backlog_path, "--remove", "TASK-01"],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(done_res.returncode, 0)
            with open(backlog_path, "r") as f:
                self.assertIn("TASK-01: Completed task", f.read())

            # Fail when TASK-99 does not exist
            missing_res = subprocess.run(
                [sys.executable, pm_script, "--backlog", backlog_path, "--remove", "TASK-99"],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(missing_res.returncode, 0)

    def test_split_backlog_task_dry_run_and_guards(self):
        pm_script = os.path.join(SCRIPTS_DIR, "pm.py")
        initial_backlog = textwrap.dedent("""\
        # Backlog

        - [x] **TASK-01: Completed task**
          - **Goal:** Already done.
          - **Files:** scripts/pm.py
          - **Criteria:** exit 0

        - [ ] **TASK-02: Oversized failed task**
          - **Goal:** Implement and test feature X.
          - **Files:** scripts/pm.py, tests/test_pm.py
          - **Criteria:** python3 -m unittest tests/test_pm.py

        - [ ] **TASK-03: Remaining pending task**
          - **Goal:** Keep this one.
          - **Files:** scripts/status.py
          - **Criteria:** exit 0
        """)

        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog_path, "w") as f:
                f.write(initial_backlog)

            # Dry-run should preview 2 atomic sub-tasks without modifying BACKLOG.md
            dry_res = subprocess.run(
                [sys.executable, pm_script, "--backlog", backlog_path, "--repo", tmpdir, "--split", "TASK-02", "--dry-run"],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(dry_res.returncode, 0)
            self.assertIn("**TASK-04:", dry_res.stdout)
            self.assertIn("**TASK-05:", dry_res.stdout)
            ok, reason = pm.validate_task_blocks(dry_res.stdout)
            self.assertTrue(ok, msg=reason)
            with open(backlog_path, "r") as f:
                self.assertEqual(f.read(), initial_backlog)

            # Refuse splitting completed TASK-01
            done_res = subprocess.run(
                [sys.executable, pm_script, "--backlog", backlog_path, "--split", "TASK-01"],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(done_res.returncode, 0)

            # Fail when TASK-99 does not exist
            missing_res = subprocess.run(
                [sys.executable, pm_script, "--backlog", backlog_path, "--split", "TASK-99"],
                capture_output=True, text=True, check=False,
            )
            self.assertNotEqual(missing_res.returncode, 0)

    def test_split_backlog_task_replaces_in_place_and_handles_empty_llm(self):
        initial_backlog = textwrap.dedent("""\
        # Backlog

        - [x] **TASK-01: Completed task**
          - **Goal:** Already done.
          - **Files:** scripts/pm.py
          - **Criteria:** exit 0

        - [ ] **TASK-02: Oversized failed task**
          - **Goal:** Implement and test feature X.
          - **Files:** scripts/pm.py, tests/test_pm.py
          - **Criteria:** python3 -m unittest tests/test_pm.py

        - [ ] **TASK-03: Remaining pending task**
          - **Goal:** Keep this one.
          - **Files:** scripts/status.py
          - **Criteria:** exit 0
        """)

        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            scope_path = os.path.join(tmpdir, "scope.md")
            with open(backlog_path, "w") as f:
                f.write(initial_backlog)
            with open(scope_path, "w") as f:
                f.write("Allowed: scripts/, tests/\n")

            # Empty LLM output must fail without modifying BACKLOG.md
            with patch("pm.scout.list_repo_files", return_value=["scripts/pm.py", "tests/test_pm.py"]), \
                 patch("pm.query_fleet", return_value=""), \
                 patch("pm.get_last_usage", return_value={"model": "scout-fleet", "tokens_in": 10, "tokens_out": 0}), \
                 patch("pm.record_telemetry"):
                rc = pm.main(["--split", "TASK-02", "--backlog", backlog_path, "--scope", scope_path, "--repo", tmpdir])
            self.assertEqual(rc, 1)
            with open(backlog_path, "r") as f:
                self.assertEqual(f.read(), initial_backlog)

            # Valid LLM split replaces TASK-02 in-place with sequential TASK-04 & TASK-05
            llm_reply = textwrap.dedent("""
            - [ ] **TASK-XX: Implement core slice for feature X**
              - **Goal:** Add core helper for feature X.
              - **Files:** scripts/pm.py
              - **Criteria:** python3 -m py_compile scripts/pm.py

            - [ ] **TASK-XX: Add unit tests for feature X**
              - **Goal:** Verify feature X edge cases.
              - **Files:** tests/test_pm.py
              - **Criteria:** python3 -m unittest tests/test_pm.py
            """).strip()

            with patch("pm.scout.list_repo_files", return_value=["scripts/pm.py", "tests/test_pm.py"]), \
                 patch("pm.query_fleet", return_value=llm_reply) as mock_fleet, \
                 patch("pm.get_last_usage", return_value={"model": "scout-fleet", "tokens_in": 100, "tokens_out": 60}), \
                 patch("pm.record_telemetry") as mock_telemetry:
                rc = pm.main(["--split", "2", "--backlog", backlog_path, "--scope", scope_path, "--repo", tmpdir])

            self.assertEqual(rc, 0)
            mock_fleet.assert_called_once()
            mock_telemetry.assert_called_once()
            self.assertEqual(mock_telemetry.call_args.kwargs["task_id"], "TASK-02")
            self.assertEqual(mock_telemetry.call_args.kwargs["status"], "split")

            with open(backlog_path, "r") as f:
                updated = f.read()
            self.assertNotIn("TASK-02: Oversized failed task", updated)
            self.assertIn("TASK-01: Completed task", updated)
            self.assertIn("TASK-04: Implement core slice for feature X", updated)
            self.assertIn("TASK-05: Add unit tests for feature X", updated)
            self.assertIn("TASK-03: Remaining pending task", updated)
            self.assertLess(updated.index("TASK-04:"), updated.index("TASK-03:"))

    def test_next_task_number_monotonic_across_archive_and_counter(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            archive_path = os.path.join(tmpdir, "BACKLOG_ARCHIVE.md")
            amase_dir = os.path.join(tmpdir, ".amase")
            os.makedirs(amase_dir, exist_ok=True)
            counter_path = os.path.join(amase_dir, "last_task_id")

            # Empty backlog + archive TASK-124 -> 125
            with open(backlog_path, "w") as f:
                f.write("# Empty Backlog\n")
            with open(archive_path, "w") as f:
                f.write("- [x] **TASK-124: Archived work**\n")
            self.assertEqual(pm.next_task_number("", repo_dir=tmpdir), 125)
            self.assertEqual(pm.next_task_number("", backlog_path=backlog_path), 125)

            # Counter with TASK-XX format higher than archive -> 131
            with open(counter_path, "w") as f:
                f.write("TASK-130\n")
            self.assertEqual(pm.next_task_number("", repo_dir=tmpdir), 131)

            # Counter with plain integer format higher than archive -> 141
            with open(counter_path, "w") as f:
                f.write("140\n")
            self.assertEqual(pm.next_task_number("", repo_dir=tmpdir), 141)

            # Invalid counter falls back cleanly to archive/backlog max
            with open(counter_path, "w") as f:
                f.write("not-a-task-id\n")
            self.assertEqual(pm.next_task_number("- [ ] **TASK-126: Active**\n", repo_dir=tmpdir), 127)

    def test_sanitize_and_append_enforce_monotonic_counter_and_never_reset(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            archive_path = os.path.join(tmpdir, "BACKLOG_ARCHIVE.md")
            scope_path = os.path.join(tmpdir, "scope.md")
            with open(backlog_path, "w") as f:
                f.write("# Backlog\n")
            with open(archive_path, "w") as f:
                f.write("- [x] **TASK-50: Archived task**\n")
            with open(scope_path, "w") as f:
                f.write("Allowed: scripts/\n")

            # LLM proposes TASK-01 despite archive having TASK-50 -> reassigned to TASK-51
            llm_reply = textwrap.dedent("""
            - [ ] **TASK-01: Hallucinated reset task**
              - **Goal:** Ensure IDs never reset to TASK-01.
              - **Files:** scripts/pm.py
              - **Criteria:** python3 -m unittest tests/test_pm.py
            """).strip()

            with patch("pm.scout.list_repo_files", return_value=["scripts/pm.py"]), \
                 patch("pm.query_fleet", return_value=llm_reply), \
                 patch("pm.get_last_usage", return_value={"model": "scout-fleet", "tokens_in": 50, "tokens_out": 20}), \
                 patch("pm.record_telemetry"):
                rc = pm.main([
                    "--objective", "Enforce monotonic IDs",
                    "--backlog", backlog_path,
                    "--scope", scope_path,
                    "--repo", tmpdir,
                    "--append",
                ])

            self.assertEqual(rc, 0)
            with open(backlog_path, "r") as f:
                backlog_content = f.read()
            self.assertIn("**TASK-51: Hallucinated reset task**", backlog_content)
            self.assertNotIn("**TASK-01:", backlog_content)

            counter_path = os.path.join(tmpdir, ".amase", "last_task_id")
            self.assertTrue(os.path.isfile(counter_path))
            with open(counter_path, "r") as f:
                self.assertEqual(f.read().strip(), "TASK-51")

            # Even if BACKLOG.md is cleared, next_task_number advances to 52 via counter
            with open(backlog_path, "w") as f:
                f.write("# Backlog\n")
            self.assertEqual(pm.next_task_number("", backlog_path=backlog_path), 52)

    def test_scout_uses_monotonic_counter_across_archive_and_counter(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            archive_path = os.path.join(tmpdir, "BACKLOG_ARCHIVE.md")
            counter_path = os.path.join(tmpdir, ".amase", "last_task_id")
            os.makedirs(os.path.dirname(counter_path), exist_ok=True)

            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write("# Backlog\n")
            with open(archive_path, "w", encoding="utf-8") as f:
                f.write("- [x] **TASK-50: Archived task**\n")
            with open(counter_path, "w", encoding="utf-8") as f:
                f.write("TASK-55\n")

            with patch("pm.scout.list_repo_files", return_value=["scripts/scout.py"]), \
                 patch("pm.scout.get_recent_commits", return_value=["abc1234 feat: sync"]):
                prompt, _ = pm.scout.build_discovery_prompt(
                    None,
                    backlog_path,
                    repo_dir=tmpdir,
                )

            self.assertIn("Start numbering new tasks at TASK-56.", prompt)
            self.assertIn("- [ ] **TASK-56: <Title>**", prompt)

            discovered = textwrap.dedent("""
            - [ ] **TASK-01: First stale discovery**
              - **Goal:** Add test coverage (`Priority`: `P0`, `Confidence`: `HIGH`)
              - **Files:** tests/test_pm.py
              - **Criteria:** python3 -m unittest tests/test_pm.py

            - [ ] **TASK-50: Colliding archive discovery**
              - **Goal:** Harden counter (`Priority`: `P1`, `Confidence`: `HIGH`)
              - **Files:** scripts/scout.py
              - **Criteria:** python3 -m unittest tests/test_pm.py
            """).strip()

            with patch("pm.scout.discover_tasks", return_value=discovered):
                rc = pm.scout.main(["--backlog", backlog_path, "--apply"])

            self.assertEqual(rc, 0)
            with open(backlog_path, "r", encoding="utf-8") as f:
                backlog_content = f.read()
            self.assertIn("**TASK-56: First stale discovery**", backlog_content)
            self.assertIn("**TASK-57: Colliding archive discovery**", backlog_content)
            self.assertNotIn("**TASK-01:", backlog_content)
            self.assertNotIn("**TASK-50:", backlog_content)

            with open(counter_path, "r", encoding="utf-8") as f:
                self.assertEqual(f.read().strip(), "TASK-57")

            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write("# Backlog\n")
            self.assertEqual(pm.next_task_number("", backlog_path=backlog_path), 58)

    def test_validate_and_sanitize_rejects_blocked_and_deferred_paths(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            amase_dir = os.path.join(tmpdir, ".amase")
            os.makedirs(amase_dir, exist_ok=True)
            scope_path = os.path.join(amase_dir, "scope.md")
            discovery_path = os.path.join(amase_dir, "discovery.md")
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")

            with open(scope_path, "w", encoding="utf-8") as f:
                f.write("## 2. Strictly Forbidden (Red Zone)\n- **Blocked:** `scripts/forbidden.py`\n")
            with open(discovery_path, "w", encoding="utf-8") as f:
                f.write(
                    "## Deferred Items\n"
                    "- [DEFERRED] **DEFER-01: Hold off on deferred module**\n"
                    "  - **Paths:** `scripts/deferred.py`\n"
                    "- [PROMOTED] **DEFER-02: Ready module**\n"
                    "  - **Paths:** `scripts/promoted.py`\n"
                )
            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write("# Backlog\n- [x] **TASK-01: Init**\n")

            forbidden_block = textwrap.dedent("""
            - [ ] **TASK-02: Touch forbidden**
              - **Goal:** Modify forbidden script.
              - **Files:** scripts/forbidden.py
              - **Criteria:** python3 -m py_compile scripts/forbidden.py
            """).strip()
            deferred_block = textwrap.dedent("""
            - [ ] **TASK-03: Touch deferred**
              - **Goal:** Modify deferred script.
              - **Files:** scripts/deferred.py
              - **Criteria:** python3 -m py_compile scripts/deferred.py
            """).strip()
            allowed_block = textwrap.dedent("""
            - [ ] **TASK-04: Touch promoted**
              - **Goal:** Modify promoted script.
              - **Files:** scripts/promoted.py
              - **Criteria:** python3 -m py_compile scripts/promoted.py
            """).strip()

            ok_forb, reason_forb = pm.validate_task_block(
                forbidden_block, scope_path=scope_path, discovery_path=discovery_path, repo_dir=tmpdir
            )
            self.assertFalse(ok_forb)
            self.assertIn("blocked", reason_forb)

            ok_def, _ = pm.validate_task_block(
                deferred_block, scope_path=scope_path, discovery_path=discovery_path, repo_dir=tmpdir
            )
            self.assertFalse(ok_def)

            ok_allow, _ = pm.validate_task_block(
                allowed_block, scope_path=scope_path, discovery_path=discovery_path, repo_dir=tmpdir
            )
            self.assertTrue(ok_allow)

            sanitized = pm.sanitize_decomposed_tasks(
                f"{forbidden_block}\n\n{deferred_block}\n\n{allowed_block}",
                backlog_text="- [x] **TASK-01: Init**\n",
                backlog_path=backlog_path,
                repo_dir=tmpdir,
                scope_path=scope_path,
                discovery_path=discovery_path,
            )
            self.assertEqual(len(sanitized), 1)
            self.assertIn("scripts/promoted.py", sanitized[0])

            with patch(
                "pm.scout.list_repo_files",
                return_value=["scripts/forbidden.py", "scripts/deferred.py", "scripts/promoted.py"],
            ):
                prompt = pm.build_decomposition_prompt(
                    "Add feature",
                    backlog_path=backlog_path,
                    scope_path=scope_path,
                    repo_dir=tmpdir,
                    discovery_path=discovery_path,
                )
            files_section = prompt.split("EXISTING REPOSITORY FILES (via git ls-files):", 1)[1].split("EXISTING BACKLOG TITLES", 1)[0]
            self.assertNotIn("scripts/forbidden.py", files_section)
            self.assertNotIn("scripts/deferred.py", files_section)
            self.assertIn("scripts/promoted.py", files_section)

    def test_collect_status_summary_is_single_line(self):
        with patch("pm.status_mod.detect_project_type", return_value="python"), \
             patch("pm.status_mod.get_git_state", return_value="Clean"), \
             patch("pm.status_mod.get_backlog_stats", return_value=("TASK-42: Compact", 2, 10)):
            summary = pm.collect_status_summary(".")

        self.assertNotIn("\n", summary)
        self.assertIn("Project: python", summary)
        self.assertIn("Tree: Clean", summary)
        self.assertIn("Backlog: 8/10 done, 2 pending", summary)
        self.assertIn("Next: TASK-42: Compact", summary)

    def test_format_toon_list_and_compact_pm_prompt_lists(self):
        self.assertEqual(pm.format_toon_list("files", []), "")
        self.assertEqual(pm.format_toon_list("files", ["  ", "\n"]), "")
        self.assertEqual(
            pm.format_toon_list("files", ["a.py", "b\tc.py\n"]),
            "files[2]: a.py\tb c.py",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog_path, "w") as f:
                f.write("- [x] **TASK-10: Bootstrap CLI**\n- [ ] **TASK-11: Add Retry**\n")

            with patch("pm.scout.list_repo_files", return_value=["amase", "scripts/pm.py"]), \
                 patch("pm.collect_status_summary", return_value="Project: python | Tree: Clean | Backlog: 1/2 done, 1 pending"):
                prompt = pm.build_decomposition_prompt(
                    objective="Compact prompt",
                    backlog_path=backlog_path,
                    repo_dir=tmpdir,
                )

        self.assertIn("PROJECT STATUS: Project: python | Tree: Clean | Backlog: 1/2 done, 1 pending", prompt)
        self.assertIn("files[2]: amase\tscripts/pm.py", prompt)
        self.assertIn("titles[2]: Bootstrap CLI\tAdd Retry", prompt)
        self.assertNotIn("- scripts/pm.py", prompt)
        self.assertNotIn("- Bootstrap CLI", prompt)

    def test_scout_payload_compacts_commits_gaps_and_strips_deferred_before_slicing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            amase_dir = os.path.join(tmpdir, ".amase")
            os.makedirs(amase_dir, exist_ok=True)
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            discovery_path = os.path.join(amase_dir, "discovery.md")

            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write("- [x] **TASK-10: Bootstrap CLI**\n")

            long_reason = "deferred detail " * 90  # >1200 chars before active proposal
            with open(discovery_path, "w", encoding="utf-8") as f:
                f.write(
                    "# Discovery\n\n"
                    "## Deferred Items\n"
                    "- [DEFERRED] **DEFER-01: Huge deferred block**\n"
                    "  - **Paths:** `scripts/deferred_only.py`\n"
                    f"  - **Reason:** {long_reason}\n\n"
                    "## Active Proposals\n"
                    "- [PROPOSED] **Keep active proposal**\n"
                )

            with patch("pm.scout.list_repo_files", return_value=["scripts/alpha.py", "scripts/beta.py", "tests/test_alpha.py"]), \
                 patch("pm.scout.get_recent_commits", return_value=["abc1234 feat: one", "def5678 fix: two"]):
                prompt, _ = pm.scout.build_discovery_prompt(
                    None,
                    backlog_path,
                    discovery_path=discovery_path,
                    repo_dir=tmpdir,
                )

        self.assertIn("commits[2]: abc1234 feat: one\tdef5678 fix: two", prompt)
        self.assertNotIn("- abc1234 feat: one", prompt)
        gaps_section = prompt.split("POTENTIAL TEST COVERAGE GAPS", 1)[1].split("ALREADY COMPLETED FEATURES", 1)[0]
        self.assertIn("gaps[1]: scripts/beta.py", gaps_section)
        self.assertNotIn("- scripts/beta.py", gaps_section)
        self.assertIn("[PROPOSED] **Keep active proposal**", prompt)
        self.assertNotIn("DEFER-01", prompt)
        self.assertNotIn("Huge deferred block", prompt)


    def test_accepted_decisions_slice_injected_capped_in_decomposition_and_split_prompts(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            amase_dir = os.path.join(tmpdir, ".amase")
            os.makedirs(amase_dir, exist_ok=True)
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            discovery_path = os.path.join(amase_dir, "discovery.md")
            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write("- [x] **TASK-01: Init**\n")
            with open(discovery_path, "w", encoding="utf-8") as f:
                f.write(
                    "# Discovery\n\n"
                    "## Active Proposals\n"
                    "- [PROPOSED] **Unreviewed idea**\n"
                    "  - **Goal:** Should stay out of PM context.\n\n"
                    "## ACCEPTED Decisions\n"
                    "- [ACCEPTED] **Use TOON lists for prompts**\n"
                    "  - **Rationale:** Keeps context compact.\n"
                    "- [ACCEPTED] **Keep worker tabs visible by default**\n"
                    "  - **Rationale:** Human oversight.\n\n"
                    "## Deferred Items\n"
                    "- [DEFERRED] **DEFER-01: Deferred item**\n"
                )
            task_block = (
                "- [ ] **TASK-02: Oversized failed task**\n"
                "  - **Goal:** Split this task.\n"
                "  - **Files:** scripts/pm.py\n"
                "  - **Criteria:** exit 0"
            )
            with patch("pm.scout.list_repo_files", return_value=["scripts/pm.py", "tests/test_pm.py"]):
                decomp_prompt = pm.build_decomposition_prompt(
                    "Plan next slice",
                    backlog_path=backlog_path,
                    repo_dir=tmpdir,
                )
                split_prompt = pm.build_split_prompt(
                    task_block,
                    backlog_path=backlog_path,
                    repo_dir=tmpdir,
                )

            for prompt in (decomp_prompt, split_prompt):
                self.assertIn("ACCEPTED DECISIONS (.amase/discovery.md):", prompt)
                self.assertIn("[ACCEPTED] **Use TOON lists for prompts**", prompt)
                self.assertIn("[ACCEPTED] **Keep worker tabs visible by default**", prompt)
                self.assertNotIn("Unreviewed idea", prompt)
                self.assertNotIn("DEFER-01", prompt)

            # Cap oversized accepted slices while keeping the most recent decisions
            long_discovery = os.path.join(amase_dir, "discovery_long.md")
            with open(long_discovery, "w", encoding="utf-8") as f:
                f.write(
                    "## Accepted Decisions\n"
                    "- [ACCEPTED] **Oldest decision**\n"
                    f"  - **Rationale:** {'x' * 1200}\n"
                    "- [ACCEPTED] **Newest decision**\n"
                    "  - **Rationale:** Keep recent context bounded.\n"
                )
            slice_text = pm._extract_accepted_decisions(
                discovery_path=long_discovery,
                repo_dir=tmpdir,
            )
            self.assertLessEqual(len(slice_text), pm.ACCEPTED_DECISIONS_MAX_CHARS)
            self.assertIn("Newest decision", slice_text)

            # Missing discovery file yields no accepted section
            with patch("pm.scout.list_repo_files", return_value=["scripts/pm.py"]):
                missing_prompt = pm.build_decomposition_prompt(
                    "Plan next slice",
                    backlog_path=backlog_path,
                    discovery_path=os.path.join(tmpdir, "no-such-discovery.md"),
                    repo_dir=tmpdir,
                )
            self.assertNotIn("ACCEPTED DECISIONS", missing_prompt)


if __name__ == "__main__":
    unittest.main()
