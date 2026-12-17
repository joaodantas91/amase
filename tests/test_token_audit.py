"""Unit tests for token_audit pruning alignment with prune-prompt.py (TASK-182)."""

import importlib.util
import os
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import token_audit  # noqa: E402


def _load_prune_prompt():
    spec = importlib.util.spec_from_file_location(
        "prune_prompt_mod", os.path.join(SCRIPTS_DIR, "prune-prompt.py")
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestTokenAuditNocompressPreservation(unittest.TestCase):
    """token_audit.prune_content must preserve <!-- nocompress --> blocks like prune-prompt.py."""

    def setUp(self):
        self.prune_mod = _load_prune_prompt()

    def test_nocompress_block_preserved_unchanged(self):
        block = (
            "<!-- nocompress -->\n"
            "KEEP trailing spaces   \n"
            "\n\n\n"
            "<!-- keep inner comment -->\n"
            "<!-- /nocompress -->"
        )
        raw = f"# Title\n{block}\nFooter\n"
        pruned = token_audit.prune_content(raw)
        self.assertIn(block, pruned)

    def test_nocompress_block_contributes_zero_savings(self):
        block = (
            "<!-- nocompress -->\n"
            "exact   content\n\n\nwith   blank   lines\n"
            "<!-- /nocompress -->"
        )
        raw = block
        pruned = token_audit.prune_content(raw)
        self.assertEqual(pruned, block)
        self.assertEqual(len(pruned.encode("utf-8")), len(raw.encode("utf-8")))
        self.assertEqual(
            token_audit.estimate_tokens(pruned), token_audit.estimate_tokens(raw)
        )

    def test_surrounding_content_still_pruned(self):
        block = "<!-- nocompress -->keep   me<!-- /nocompress -->"
        raw = (
            "# Head   \n"
            "<!-- outside comment -->\n"
            "\n\n\n"
            f"{block}\n"
            "\n\n\n"
            "Tail   \n"
        )
        pruned = token_audit.prune_content(raw)
        self.assertIn(block, pruned)
        self.assertNotIn("outside comment", pruned)
        self.assertIn("# Head\n", pruned)
        self.assertTrue(pruned.endswith("Tail"))

    def test_prune_content_matches_prune_prompt(self):
        samples = [
            "# A   \n\n\n<!-- c -->\nB\n",
            "<!--nocompress-->x  \n\n\ny<!--/nocompress-->\n<!-- z -->\n",
            "clean text only\n",
        ]
        for raw in samples:
            self.assertEqual(
                token_audit.prune_content(raw),
                self.prune_mod.prune_prompt(raw).strip(),
                f"mismatch for sample: {raw!r}",
            )

    def test_audit_file_reports_no_savings_for_nocompress_only_file(self):
        block = (
            "<!-- nocompress -->\n"
            "pinned   line\n\n\n\n"
            "<!-- inner <!-- comment --> stays -->\n"
            "<!-- /nocompress -->"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            fp = os.path.join(tmpdir, "pinned.md")
            with open(fp, "w", encoding="utf-8") as f:
                f.write(block)

            res = token_audit.audit_file(fp, max_bytes=3072, max_tokens=768)
            self.assertEqual(res["savings_bytes"], 0)
            self.assertEqual(res["savings_tokens"], 0)
            self.assertEqual(res["bytes"], res["pruned_bytes"])
            self.assertEqual(res["tokens"], res["pruned_tokens"])


if __name__ == "__main__":
    unittest.main()
