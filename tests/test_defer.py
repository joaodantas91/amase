#!/usr/bin/env python3
"""Unit tests for scripts/defer.py."""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

SCRIPTS_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "scripts")
)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import defer


class TestDeferManager(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.repo_dir = self.tmpdir.name
        self.amase_dir = os.path.join(self.repo_dir, ".amase")
        os.makedirs(self.amase_dir, exist_ok=True)
        self.discovery_path = os.path.join(self.amase_dir, "discovery.md")
        self.scope_path = os.path.join(self.amase_dir, "scope.md")

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_add_creates_discovery_and_increments_ids(self) -> None:
        first = defer.add_defer(
            title="Defer legacy migration",
            paths=["scripts/legacy.py", "docs/old/"],
            reason="Wait for v2 schema",
            discovery_path=self.discovery_path,
        )
        self.assertEqual(first["id"], "DEFER-01")
        self.assertEqual(first["status"], "DEFERRED")
        self.assertEqual(first["paths"], ["scripts/legacy.py", "docs/old/"])

        second = defer.add_defer(
            title="Defer telemetry refactor",
            paths="scripts/telemetry.py",
            reason="Low priority",
            discovery_path=self.discovery_path,
        )
        self.assertEqual(second["id"], "DEFER-02")

        listed = defer.list_defers(discovery_path=self.discovery_path)
        self.assertEqual([item["id"] for item in listed], ["DEFER-01", "DEFER-02"])

    def test_add_preserves_existing_active_proposals(self) -> None:
        with open(self.discovery_path, "w", encoding="utf-8") as f:
            f.write(
                "# Discovery\n\n## Active Proposals\n\n"
                "- [PROPOSED] **Keep me**\n"
                "  - **Status:** Approved\n"
            )

        defer.add_defer(
            title="Hold UI rewrite",
            paths=["ui/"],
            reason="Out of sprint",
            discovery_path=self.discovery_path,
        )

        with open(self.discovery_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("- [PROPOSED] **Keep me**", content)
        self.assertIn("- [DEFERRED] **DEFER-01: Hold UI rewrite**", content)

    def test_add_empty_title_raises(self) -> None:
        with self.assertRaises(ValueError):
            defer.add_defer(title="   ", discovery_path=self.discovery_path)

    def test_promote_updates_status_and_unblocks_paths(self) -> None:
        defer.add_defer(
            title="Pause billing module",
            paths=["scripts/billing.py", "billing/"],
            reason="Waiting on spec",
            discovery_path=self.discovery_path,
        )
        self.assertTrue(
            defer.is_blocked_path(
                "scripts/billing.py",
                scope_path=self.scope_path,
                discovery_path=self.discovery_path,
            )
        )
        self.assertTrue(
            defer.is_blocked_path(
                "billing/invoice.py",
                scope_path=self.scope_path,
                discovery_path=self.discovery_path,
            )
        )

        promoted = defer.promote_defer("defer-1", discovery_path=self.discovery_path)
        self.assertEqual(promoted["id"], "DEFER-01")
        self.assertEqual(promoted["status"], "PROPOSED")

        # Active deferred list excludes promoted item; include_promoted=True includes it
        self.assertEqual(defer.list_defers(discovery_path=self.discovery_path), [])
        all_items = defer.list_defers(
            discovery_path=self.discovery_path, include_promoted=True
        )
        self.assertEqual(len(all_items), 1)
        self.assertEqual(all_items[0]["status"], "PROPOSED")

        # Promoted item no longer blocks its paths
        self.assertFalse(
            defer.is_blocked_path(
                "scripts/billing.py",
                scope_path=self.scope_path,
                discovery_path=self.discovery_path,
            )
        )

        # Promoting again raises ValueError
        with self.assertRaises(ValueError):
            defer.promote_defer("DEFER-01", discovery_path=self.discovery_path)

    def test_promote_missing_id_raises(self) -> None:
        with self.assertRaises(ValueError):
            defer.promote_defer("DEFER-99", discovery_path=self.discovery_path)

    def test_is_blocked_path_against_scope_red_zone_and_globs(self) -> None:
        with open(self.scope_path, "w", encoding="utf-8") as f:
            f.write(
                "# Scope\n\n"
                "## 1. Allowed Scope (Green Zone)\n"
                "- Python scripts in `scripts/`.\n\n"
                "## 2. Strictly Forbidden (Red Zone)\n"
                "- **NO Hardcoded Secrets:** Use `os.environ/...` and never touch `.env` or `secrets/*.key`.\n"
                "- **NO Infra Edits:** Never touch `infra/`.\n"
                "- **NO Scope Edits:** Never modify `.amase/scope.md`.\n"
                "Forbidden: legacy/, *.pem\n"
            )

        self.assertTrue(
            defer.is_blocked_path(
                ".env", scope_path=self.scope_path, discovery_path=self.discovery_path
            )
        )
        self.assertTrue(
            defer.is_blocked_path(
                "./infra/main.tf",
                scope_path=self.scope_path,
                discovery_path=self.discovery_path,
            )
        )
        self.assertTrue(
            defer.is_blocked_path(
                "secrets/prod.key",
                scope_path=self.scope_path,
                discovery_path=self.discovery_path,
            )
        )
        self.assertTrue(
            defer.is_blocked_path(
                ".amase/scope.md",
                scope_path=self.scope_path,
                discovery_path=self.discovery_path,
            )
        )
        self.assertTrue(
            defer.is_blocked_path(
                "certs/dev.pem",
                scope_path=self.scope_path,
                discovery_path=self.discovery_path,
            )
        )
        self.assertTrue(
            defer.is_blocked_path(
                "legacy\\old.py",
                scope_path=self.scope_path,
                discovery_path=self.discovery_path,
            )
        )

        # Allowed Green Zone paths and empty inputs
        self.assertFalse(
            defer.is_blocked_path(
                "scripts/pm.py",
                scope_path=self.scope_path,
                discovery_path=self.discovery_path,
            )
        )
        self.assertFalse(
            defer.is_blocked_path(
                "", scope_path=self.scope_path, discovery_path=self.discovery_path
            )
        )

    def test_strip_deferred_sections(self) -> None:
        text = (
            "# Discovery\n\n"
            "## Active Proposals\n\n"
            "- [PROPOSED] **Active item**\n"
            "  - **Goal:** Keep this\n\n"
            "## Deferred Items\n\n"
            "- [DEFERRED] **DEFER-01: Hidden item**\n"
            "  - **Paths:** `scripts/x.py`\n"
            "  - **Reason:** Later\n"
        )
        stripped = defer.strip_deferred_sections(text)
        self.assertIn("- [PROPOSED] **Active item**", stripped)
        self.assertNotIn("[DEFERRED]", stripped)
        self.assertNotIn("DEFER-01", stripped)
        self.assertNotIn("## Deferred Items", stripped)

    def test_cli_add_list_check_promote(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = defer.main(
                [
                    "add",
                    "Defer docs overhaul",
                    "--paths",
                    "docs/arch.md,scripts/old.py",
                    "--reason",
                    "Next milestone",
                    "--repo",
                    self.repo_dir,
                ]
            )
        self.assertEqual(rc, 0)
        self.assertIn("DEFER-01", buf.getvalue())

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = defer.main(["list", "--json", "--repo", self.repo_dir])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["id"], "DEFER-01")

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = defer.main(["check", "docs/arch.md", "--repo", self.repo_dir])
        self.assertEqual(rc, 1)
        self.assertIn("BLOCKED:", buf.getvalue())

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = defer.main(["promote", "DEFER-01", "--repo", self.repo_dir])
        self.assertEqual(rc, 0)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = defer.main(["check", "docs/arch.md", "--repo", self.repo_dir])
        self.assertEqual(rc, 0)
        self.assertIn("ALLOWED:", buf.getvalue())

        with patch("sys.stderr", new=io.StringIO()):
            rc = defer.main(["promote", "DEFER-99", "--repo", self.repo_dir])
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
