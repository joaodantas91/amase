import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch

SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import scout


class TestScout(unittest.TestCase):
    def test_extract_task_ids(self):
        text = textwrap.dedent("""
        # Backlog
        - [x] **TASK-01: First task**
        - [ ] **TASK-02: Second task**
        - [ ] **TASK-54-A: Multi-segment task**
        """).strip()
        ids = scout.extract_task_ids(text)
        self.assertEqual(ids, {"TASK-01", "TASK-02", "TASK-54-A"})

    def test_extract_all_backlog_titles(self):
        text = textwrap.dedent("""
        - [x] **TASK-57: Lever ATS Adapter - Page Detection & Field Mapping**
        - [x] **TASK-58: Popup Profile Selector**
        - [ ] **TASK-59: Ashby ATS Platform Adapter**
        """).strip()
        titles = scout.extract_all_backlog_titles(text)
        self.assertEqual(len(titles), 3)
        self.assertIn("Lever ATS Adapter - Page Detection & Field Mapping", titles)
        self.assertIn("Popup Profile Selector", titles)
        self.assertIn("Ashby ATS Platform Adapter", titles)

    def test_extract_task_blocks(self):
        text = textwrap.dedent("""
        - [ ] **TASK-10: Test Suite Overhaul**
          - **Goal:** Improve unit test coverage across all core modules.
          - **Files:** tests/app.test.ts
          - **Criteria:** 100% tests pass.

        - [ ] **TASK-11: UI Refactor**
          - **Goal:** Centralize CSS tokens.
          - **Files:** src/tokens.css
          - **Criteria:** Zero raw hex values.
        """).strip()
        blocks = scout.extract_task_blocks(text)
        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[0]["id"], "TASK-10")
        self.assertIn("Test Suite Overhaul", blocks[0]["title"])
        self.assertIn("**Goal:** Improve unit test coverage", blocks[0]["text"])
        self.assertEqual(blocks[1]["id"], "TASK-11")

    def test_normalize_title_tokens(self):
        tokens = scout.normalize_title_tokens("Lever ATS Adapter - Page Detection & Field Mapping")
        self.assertIn("lever", tokens)
        self.assertIn("adapter", tokens)
        # Generic terms should be stripped
        self.assertNotIn("detection", tokens)
        self.assertNotIn("mapping", tokens)
        self.assertNotIn("and", tokens)
        self.assertNotIn("the", tokens)

    def test_is_duplicate_title(self):
        existing = [
            "Lever ATS Adapter – Page Detection & Field Mapping",
            "QuickFill Floating Bar – In-Page Autofill Trigger",
            "Greenhouse ATS Adapter & Custom Field Detection"
        ]

        # Near-identical or re-phrased duplicate slices should be flagged
        self.assertTrue(scout.is_duplicate_title("Lever ATS Adapter – Field Mapping Implementation", existing))
        self.assertTrue(scout.is_duplicate_title("QuickFill Floating Bar UI – Trigger Autofill", existing))
        self.assertTrue(scout.is_duplicate_title("Greenhouse ATS Platform Adapter", existing))

        # Distinct new slices should NOT be flagged as duplicates
        self.assertFalse(scout.is_duplicate_title("Ashby ATS Platform Adapter & Custom Field Detection", existing))
        self.assertFalse(scout.is_duplicate_title("Multilingual Diacritic-Folding Heuristic Matcher", existing))
        self.assertFalse(scout.is_duplicate_title("Production Chrome & Firefox Package Integrity CI Verification", existing))

    def test_list_repo_files_generic_and_filters_assets(self):
        mock_stdout = "\n".join([
            ".agents/skills/ui-ux-pro-max/data/colors.csv",
            "skills/ponytail/SKILL.md",
            "assets/logo.png",
            "package-lock.json",
            "config/settings.yaml",
            "amase",
            "scripts/scout.py",
            "personas/scout.md",
            "tests/test_scout.py",
        ])
        mock_proc = subprocess.CompletedProcess(args=["git", "ls-files"], returncode=0, stdout=mock_stdout, stderr="")
        with patch("scout.subprocess.run", return_value=mock_proc) as mock_run:
            files = scout.list_repo_files(repo_dir="/tmp/repo", limit=20)
        mock_run.assert_called_once()
        cmd = mock_run.call_args[0][0]
        self.assertEqual(cmd, ["git", "-C", "/tmp/repo", "ls-files"])
        self.assertIn("scripts/scout.py", files)
        self.assertIn("personas/scout.md", files)
        self.assertIn("tests/test_scout.py", files)
        self.assertIn("amase", files)
        self.assertNotIn("assets/logo.png", files)
        self.assertNotIn("config/settings.yaml", files)
        self.assertNotIn(".agents/skills/ui-ux-pro-max/data/colors.csv", files)
        self.assertNotIn("skills/ponytail/SKILL.md", files)

    def test_find_test_gaps(self):
        files = [
            "scripts/scout.py",
            "scripts/fleet.py",
            "scripts/status.py",
            "tests/test_scout.py",
            "tests/test_status.py",
            "personas/scout.md",
        ]
        gaps = scout.find_test_gaps(files)
        self.assertEqual(gaps, ["scripts/fleet.py"])

    def test_build_discovery_prompt_includes_scope_discovery_commits_and_gaps(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            scope_path = os.path.join(tmpdir, "scope.md")
            discovery_path = os.path.join(tmpdir, "discovery.md")
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            with open(scope_path, "w") as f:
                f.write("Allowed: scripts/\nForbidden: secrets\n")
            with open(discovery_path, "w") as f:
                f.write("- [PROPOSED] Add fleet unit tests\n")
            with open(backlog_path, "w") as f:
                f.write("- [x] **TASK-01: Init repo**\n- [ ] **TASK-02: Next step**\n")

            with patch("scout.list_repo_files", return_value=["scripts/fleet.py", "tests/test_scout.py"]), \
                 patch("scout.get_recent_commits", return_value=["abc1234 feat: update scout"]):
                prompt, _ = scout.build_discovery_prompt(
                    None,
                    backlog_path,
                    scope_path=scope_path,
                    discovery_path=discovery_path,
                    repo_dir=tmpdir,
                )

            self.assertIn("Allowed: scripts/", prompt)
            self.assertIn("Add fleet unit tests", prompt)
            self.assertIn("abc1234 feat: update scout", prompt)
            self.assertIn("scripts/fleet.py", prompt)
            self.assertIn("POTENTIAL TEST COVERAGE GAPS", prompt)
            self.assertIn("Init repo", prompt)
            self.assertIn("Priority", prompt)
            self.assertIn("Confidence", prompt)

    def test_parse_priority_confidence_and_score(self):
        block_a = (
            "- [ ] **TASK-21: Fix race condition**\n"
            "  - **Goal:** Add lock (`Priority`: `P0`, `Confidence`: `HIGH`, `Evidence`: `scripts/run.py:12`)"
        )
        block_b = (
            "- [ ] **TASK-22: Refactor helper**\n"
            "  - **Goal:** Clean up helper (Priority: P3, Confidence: medium)"
        )
        block_c = (
            "- [ ] **TASK-23: Unscored task**\n"
            "  - **Goal:** Do something"
        )
        self.assertEqual(scout.parse_priority_confidence(block_a), ("P0", "HIGH"))
        self.assertEqual(scout.parse_priority_confidence(block_b), ("P3", "MEDIUM"))
        self.assertEqual(scout.parse_priority_confidence(block_c), ("P2", "LOW"))

        self.assertGreater(scout.score_finding("P0", "HIGH"), scout.score_finding("P0", "MEDIUM"))
        self.assertGreater(scout.score_finding("P0", "LOW"), scout.score_finding("P1", "HIGH"))
        self.assertGreater(scout.score_finding("P1", "HIGH"), scout.score_finding("P2", "HIGH"))

    def test_score_and_sort_findings_orders_by_priority_then_confidence(self):
        raw = textwrap.dedent("""
        - [ ] **TASK-30: Low priority item**
          - **Goal:** Minor cleanup (`Priority`: `P3`, `Confidence`: `HIGH`)
          - **Files:** scripts/a.py
          - **Criteria:** exit 0

        - [ ] **TASK-31: Critical blocker**
          - **Goal:** Fix crash (`Priority`: `P0`, `Confidence`: `HIGH`)
          - **Files:** scripts/b.py
          - **Criteria:** exit 0

        - [ ] **TASK-32: High priority medium confidence**
          - **Goal:** Improve check (`Priority`: `P1`, `Confidence`: `MEDIUM`)
          - **Files:** scripts/c.py
          - **Criteria:** exit 0
        """).strip()
        sorted_blocks = scout.score_and_sort_findings(raw)
        self.assertEqual([b["id"] for b in sorted_blocks], ["TASK-31", "TASK-32", "TASK-30"])
        self.assertEqual(sorted_blocks[0]["priority"], "P0")
        self.assertEqual(sorted_blocks[0]["confidence"], "HIGH")

    def test_main_report_only_default_does_not_modify_backlog(self):
        discovered = textwrap.dedent("""
        - [ ] **TASK-40: Add unit tests for fleet**
          - **Goal:** Cover fleet retries (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/fleet.py:10`)
          - **Files:** tests/test_fleet.py
          - **Criteria:** python3 -m unittest tests/test_fleet.py
        """).strip()
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write("# Backlog\n\n- [x] **TASK-01: Init**\n")

            with patch("scout.discover_tasks", return_value=discovered):
                rc = scout.main(["--backlog", backlog_path])

            self.assertEqual(rc, 0)
            with open(backlog_path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertNotIn("TASK-40", content)

    def test_main_apply_queues_only_eligible_high_confidence_findings(self):
        discovered = textwrap.dedent("""
        - [ ] **TASK-41: Low confidence speculative**
          - **Goal:** Speculative tweak (`Priority`: `P0`, `Confidence`: `LOW`)
          - **Files:** scripts/a.py
          - **Criteria:** exit 0

        - [ ] **TASK-42: Medium confidence finding**
          - **Goal:** Possible improvement (`Priority`: `P1`, `Confidence`: `MEDIUM`)
          - **Files:** scripts/b.py
          - **Criteria:** exit 0

        - [ ] **TASK-43: High confidence critical fix**
          - **Goal:** Fix verified bug (`Priority`: `P1`, `Confidence`: `HIGH`, `Evidence`: `scripts/c.py:5`)
          - **Files:** scripts/c.py
          - **Criteria:** exit 0

        - [ ] **TASK-01: Duplicate existing ID**
          - **Goal:** Already exists (`Priority`: `P0`, `Confidence`: `HIGH`)
          - **Files:** scripts/d.py
          - **Criteria:** exit 0
        """).strip()
        with tempfile.TemporaryDirectory() as tmpdir:
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")
            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write("# Backlog\n\n- [x] **TASK-01: Init**\n")

            with patch("scout.discover_tasks", return_value=discovered):
                rc = scout.main(["--backlog", backlog_path, "--apply"])

            self.assertEqual(rc, 0)
            with open(backlog_path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("TASK-43", content)
            self.assertNotIn("TASK-41", content)
            self.assertNotIn("TASK-42", content)
            self.assertEqual(content.count("TASK-01"), 1)

    def test_cli_help_includes_apply_flag(self):
        scout_script = os.path.join(SCRIPTS_DIR, "scout.py")
        res = subprocess.run(
            [sys.executable, scout_script, "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("--apply", res.stdout)

    def test_build_discovery_prompt_strips_deferred_and_filters_blocked_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            amase_dir = os.path.join(tmpdir, ".amase")
            os.makedirs(amase_dir, exist_ok=True)
            scope_path = os.path.join(amase_dir, "scope.md")
            discovery_path = os.path.join(amase_dir, "discovery.md")
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")

            with open(scope_path, "w", encoding="utf-8") as f:
                f.write("## 2. Strictly Forbidden (Red Zone)\n- **Blocked:** `scripts/secret_zone.py`\n")
            with open(discovery_path, "w", encoding="utf-8") as f:
                f.write(
                    "# Discovery\n\n"
                    "## Active Proposals\n"
                    "- Improve `scripts/active.py` reliability.\n\n"
                    "## Deferred Items\n"
                    "- [DEFERRED] **DEFER-01: Defer noisy module**\n"
                    "  - **Paths:** `scripts/deferred_mod.py`\n"
                    "  - **Reason:** Wait for refactor\n"
                )
            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write("# Backlog\n- [x] **TASK-01: Init**\n")

            with patch(
                "scout.list_repo_files",
                return_value=["scripts/secret_zone.py", "scripts/deferred_mod.py", "scripts/active.py"],
            ), patch("scout.get_recent_commits", return_value=[]):
                prompt, _ = scout.build_discovery_prompt(
                    None,
                    backlog_path,
                    scope_path=scope_path,
                    discovery_path=discovery_path,
                    repo_dir=tmpdir,
                )

            self.assertIn("Improve `scripts/active.py` reliability.", prompt)
            self.assertNotIn("DEFER-01", prompt)
            self.assertNotIn("Defer noisy module", prompt)
            self.assertNotIn("scripts/deferred_mod.py", prompt)
            files_section = prompt.split("EXISTING REPOSITORY FILES", 1)[1]
            self.assertNotIn("scripts/secret_zone.py", files_section)
            self.assertNotIn("scripts/deferred_mod.py", files_section)
            self.assertIn("- scripts/active.py", files_section)
            gaps_section = prompt.split("POTENTIAL TEST COVERAGE GAPS", 1)[1].split("EXISTING REPOSITORY FILES", 1)[0]
            self.assertNotIn("scripts/secret_zone.py", gaps_section)
            self.assertNotIn("scripts/deferred_mod.py", gaps_section)

    def test_filter_and_queue_reject_blocked_or_deferred_tasks(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            amase_dir = os.path.join(tmpdir, ".amase")
            os.makedirs(amase_dir, exist_ok=True)
            scope_path = os.path.join(amase_dir, "scope.md")
            discovery_path = os.path.join(amase_dir, "discovery.md")
            backlog_path = os.path.join(tmpdir, "BACKLOG.md")

            with open(scope_path, "w", encoding="utf-8") as f:
                f.write("## 2. Strictly Forbidden (Red Zone)\n- **Blocked:** `scripts/secret_zone.py`\n")
            with open(discovery_path, "w", encoding="utf-8") as f:
                f.write(
                    "## Deferred Items\n"
                    "- [DEFERRED] **DEFER-01: Defer module**\n"
                    "  - **Paths:** `scripts/deferred_mod.py`\n"
                )
            with open(backlog_path, "w", encoding="utf-8") as f:
                f.write("# Backlog\n- [x] **TASK-01: Init**\n")

            raw = (
                "- [ ] **TASK-02: Blocked task**\n"
                "  - **Goal:** Touch blocked (`Priority`: `P0`, `Confidence`: `HIGH`)\n"
                "  - **Files:** scripts/secret_zone.py\n"
                "  - **Criteria:** exit 0\n\n"
                "- [ ] **TASK-03: Deferred task**\n"
                "  - **Goal:** Touch deferred (`Priority`: `P0`, `Confidence`: `HIGH`)\n"
                "  - **Files:** scripts/deferred_mod.py\n"
                "  - **Criteria:** exit 0\n\n"
                "- [ ] **TASK-04: Allowed task**\n"
                "  - **Goal:** Touch allowed (`Priority`: `P1`, `Confidence`: `HIGH`)\n"
                "  - **Files:** scripts/allowed.py\n"
                "  - **Criteria:** exit 0\n"
            )

            filtered_text = scout.filter_blocked_tasks(
                raw, scope_path=scope_path, discovery_path=discovery_path, repo_dir=tmpdir
            )
            self.assertNotIn("TASK-02", filtered_text)
            self.assertNotIn("TASK-03", filtered_text)
            self.assertIn("TASK-04", filtered_text)

            findings = scout.score_and_sort_findings(raw)
            queued = scout.queue_findings_to_backlog(
                findings,
                backlog_path,
                scope_path=scope_path,
                discovery_path=discovery_path,
                repo_dir=tmpdir,
            )
            self.assertEqual(len(queued), 1)
            self.assertIn("scripts/allowed.py", queued[0]["text"])


if __name__ == "__main__":
    unittest.main()
