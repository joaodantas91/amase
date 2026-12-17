import os
import sys
import time
import subprocess
import tempfile
import unittest

SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import quota_manager


class TestQuotaManager(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.cache_file = os.path.join(self.temp_dir.name, "test_quota.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_normalize_provider(self):
        self.assertEqual(quota_manager.normalize_provider("opencode-go/deepseek-v4.1-flash"), "opencode-go")
        self.assertEqual(quota_manager.normalize_provider("opencode/nemotron-3.5-lightning-free"), "opencode")
        self.assertEqual(quota_manager.normalize_provider("nvidia/nvidia/nemotron-3.5-lightning-30b-a3b"), "nvidia")
        self.assertEqual(quota_manager.normalize_provider("openrouter/openrouter/free"), "openrouter")
        self.assertEqual(quota_manager.normalize_provider("groq/llama-3.3-70b-versatile"), "groq")
        self.assertEqual(quota_manager.normalize_provider("ollama/qwen2.5-coder:14b"), "ollama")

    def test_record_and_check_quota(self):
        # Initially available
        avail, msg = quota_manager.check_quota("opencode/beam-free", cache_file=self.cache_file)
        self.assertTrue(avail)
        self.assertEqual(msg, "")

        # Record model-level exhaustion with 1-second TTL
        quota_manager.record_exhaustion("opencode/beam-free", reason="Rate limit reached", ttl=1, cache_file=self.cache_file)

        # Immediately check -> should be exhausted
        avail, msg = quota_manager.check_quota("opencode/beam-free", cache_file=self.cache_file)
        self.assertFalse(avail)
        self.assertIn("opencode/beam-free", msg)
        self.assertIn("Rate limit reached", msg)

        # Another model in the same provider stays available at model-level cooldown
        avail_other, _ = quota_manager.check_quota("opencode/flint-40b-free", cache_file=self.cache_file)
        self.assertTrue(avail_other)

        # Wait past TTL
        time.sleep(1.1)
        avail_after, _ = quota_manager.check_quota("opencode/beam-free", cache_file=self.cache_file)
        self.assertTrue(avail_after)

    def test_provider_wide_cooldown_blocks_pool(self):
        quota_manager.record_exhaustion(
            "opencode-go/deepseek-v4.1-flash",
            reason="account quota exhausted",
            ttl=60,
            cache_file=self.cache_file,
            provider_wide=True,
        )
        avail, msg = quota_manager.check_quota("opencode-go/deepseek-v4.1-flash", cache_file=self.cache_file)
        self.assertFalse(avail)
        self.assertIn("Provider 'opencode-go'", msg)
        avail_sibling, _ = quota_manager.check_quota("opencode-go/deepseek-v4.1-flash-fast", cache_file=self.cache_file)
        self.assertFalse(avail_sibling)
        avail_other_provider, _ = quota_manager.check_quota("opencode/nemotron-3.5-lightning-free", cache_file=self.cache_file)
        self.assertTrue(avail_other_provider)

    def test_clear_cache(self):
        quota_manager.record_exhaustion("nvidia/model-a", ttl=60, cache_file=self.cache_file)
        quota_manager.record_exhaustion("groq/model-b", ttl=60, cache_file=self.cache_file)

        # Clear specific provider
        quota_manager.clear_cache(provider="nvidia", cache_file=self.cache_file)
        avail_nv, _ = quota_manager.check_quota("nvidia/model-a", cache_file=self.cache_file)
        self.assertTrue(avail_nv)
        avail_gq, _ = quota_manager.check_quota("groq/model-b", cache_file=self.cache_file)
        self.assertFalse(avail_gq)

        # Clear all
        quota_manager.clear_cache(provider=None, cache_file=self.cache_file)
        avail_all, _ = quota_manager.check_quota("groq/model-b", cache_file=self.cache_file)
        self.assertTrue(avail_all)

    def test_negative_cache_invalid_model_isolated_to_model(self):
        quota_manager.record_invalid_model(
            "opencode/bad-model-free",
            reason="ProviderModelNotFoundError",
            ttl=1,
            cache_file=self.cache_file,
        )

        # Invalid model should be blocked
        avail_bad, msg_bad = quota_manager.check_quota("opencode/bad-model-free", cache_file=self.cache_file)
        self.assertFalse(avail_bad)
        self.assertIn("opencode/bad-model-free", msg_bad)
        self.assertIn("ProviderModelNotFoundError", msg_bad)

        # Sibling model in the same provider pool must still be available
        avail_sibling, _ = quota_manager.check_quota("opencode/beam-free", cache_file=self.cache_file)
        self.assertTrue(avail_sibling)

        # Wait past TTL -> invalid model becomes available again
        time.sleep(1.1)
        avail_after, _ = quota_manager.check_quota("opencode/bad-model-free", cache_file=self.cache_file)
        self.assertTrue(avail_after)

    def test_record_exhaustion_routes_invalid_model_errors(self):
        self.assertTrue(quota_manager.is_invalid_model_error("Model not found: foo"))
        self.assertTrue(quota_manager.is_invalid_model_error("invalid_model"))
        self.assertFalse(quota_manager.is_invalid_model_error("rate_limit_exceeded"))

        quota_manager.record_exhaustion(
            "nvidia/missing-model",
            reason="invalid_model: model_not_found",
            ttl=60,
            cache_file=self.cache_file,
        )

        avail_bad, _ = quota_manager.check_quota("nvidia/missing-model", cache_file=self.cache_file)
        self.assertFalse(avail_bad)

        # Other nvidia models remain unaffected
        avail_other, _ = quota_manager.check_quota("nvidia/valid-model", cache_file=self.cache_file)
        self.assertTrue(avail_other)

        # Clearing by model name removes only that model's negative cache
        quota_manager.clear_cache(provider="nvidia/missing-model", cache_file=self.cache_file)
        avail_cleared, _ = quota_manager.check_quota("nvidia/missing-model", cache_file=self.cache_file)
        self.assertTrue(avail_cleared)

    def test_cli_record_invalid_and_check(self):
        script = os.path.join(SCRIPTS_DIR, "quota_manager.py")
        rec = subprocess.run(
            [sys.executable, script, "--file", self.cache_file, "--record-invalid", "groq/bad-model", "--ttl", "60"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(rec.returncode, 0)

        chk = subprocess.run(
            [sys.executable, script, "--file", self.cache_file, "--check", "groq/bad-model"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(chk.returncode, 1)
        self.assertIn("[INVALID_MODEL]", chk.stdout)

        chk_sibling = subprocess.run(
            [sys.executable, script, "--file", self.cache_file, "--check", "groq/llama-3.3-70b-versatile"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(chk_sibling.returncode, 0)


if __name__ == "__main__":
    unittest.main()
