import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import model_registry


class TestModelRegistryConfig(unittest.TestCase):
    def test_load_config_accepts_v3_and_rejects_v2(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            os.makedirs(os.path.join(tmpdir, ".amase"), exist_ok=True)
            cfg_path = os.path.join(tmpdir, ".amase", "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"schema_version": 3, "routing": {"prefer": "paid"}}, f)
            cfg = model_registry.load_config(tmpdir)
            self.assertEqual(cfg["schema_version"], 3)

            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"schema_version": 2, "model_tier": "free"}, f)
            with self.assertRaises(model_registry.SchemaVersionError) as ctx:
                model_registry.load_config(tmpdir)
            self.assertIn("schema v2", str(ctx.exception))
            self.assertIn(".v2.bak", str(ctx.exception))

    def test_missing_config_returns_empty_dict(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self.assertEqual(model_registry.load_config(tmpdir), {})


class TestModelRegistryEntries(unittest.TestCase):
    def test_build_entry_infers_identities_and_tiers(self):
        paid = model_registry.build_entry(
            "opencode-go/deepseek-v4.1-flash",
            metadata={"tier": "paid", "cost": {"input": 0.15, "output": 0.6}},
        )
        self.assertEqual(paid["runner"], "opencode")
        self.assertEqual(paid["provider"], "opencode-go")
        self.assertEqual(paid["model"], "deepseek-v4.1-flash")
        self.assertEqual(paid["tier"], "paid")
        self.assertEqual(paid["cost"], {"input": 0.15, "output": 0.6})

        free = model_registry.build_entry("opencode/deepseek-v4.1-flash-free")
        self.assertEqual(free["tier"], "free")
        self.assertFalse(free["local"])

        agy = model_registry.build_entry("agy/gemini-4-hydrogen-low")
        self.assertEqual(agy["runner"], "agy")
        self.assertEqual(agy["provider"], "agy")
        self.assertEqual(agy["model"], "gemini-4-hydrogen-low")

        local = model_registry.build_entry("ollama/qwen2.5-coder:14b")
        self.assertEqual(local["runner"], "ollama")
        self.assertEqual(local["tier"], "free")
        self.assertTrue(local["local"])

        unknown = model_registry.build_entry("nvidia/nvidia/nemotron-3.5-bolt-e4b")
        self.assertEqual(unknown["runner"], "opencode")
        self.assertEqual(unknown["provider"], "nvidia")
        self.assertEqual(unknown["tier"], "unknown")

    def test_metadata_runner_override(self):
        entry = model_registry.build_entry(
            "custom/provider-model",
            metadata={"runner": "agy", "tier": "paid", "local": False},
        )
        self.assertEqual(entry["runner"], "agy")
        self.assertEqual(entry["tier"], "paid")

    def test_discover_models_overlays_metadata_and_keeps_unavailable_configured(self):
        config = {
            "models": {
                "opencode-go/deepseek-v4.1-flash": {"tier": "paid", "runner": "opencode"},
                "missing/stale-model": {"tier": "free"},
            },
            "persona_routing": {"builder": ["missing/stale-model"]},
        }
        raw = {
            "opencode": ["opencode-go/deepseek-v4.1-flash", "opencode/deepseek-v4.1-flash-free"],
            "agy": [],
            "ollama": ["ollama/test-local"],
        }
        entries = model_registry.discover_models(config, raw_override=raw)
        by_id = {e["id"]: e for e in entries}
        self.assertEqual(by_id["opencode-go/deepseek-v4.1-flash"]["tier"], "paid")
        self.assertEqual(by_id["opencode/deepseek-v4.1-flash-free"]["tier"], "free")
        self.assertTrue(by_id["ollama/test-local"]["local"])
        self.assertFalse(by_id["missing/stale-model"]["available"])
        self.assertEqual(by_id["missing/stale-model"]["source"], "configured")

    def test_discover_adapters_parse_cli_and_ollama(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            oc = os.path.join(tmpdir, "opencode")
            with open(oc, "w", encoding="utf-8") as f:
                f.write("#!/usr/bin/env bash\necho 'opencode-go/deepseek-v4.1-flash'\necho 'opencode/deepseek-v4.1-flash-free'\n")
            os.chmod(oc, 0o755)
            with patch.dict(os.environ, {"OPENCODE_BIN": oc}):
                ids = model_registry._discover_opencode()
            self.assertEqual(ids, ["opencode-go/deepseek-v4.1-flash", "opencode/deepseek-v4.1-flash-free"])

            agy = os.path.join(tmpdir, "agy")
            with open(agy, "w", encoding="utf-8") as f:
                f.write("#!/usr/bin/env bash\necho '[{\"model\":\"gemini-4-hydrogen-low\"}]'\n")
            os.chmod(agy, 0o755)
            with patch.dict(os.environ, {"AGY_BIN": agy}):
                agy_ids = model_registry._discover_agy()
            self.assertEqual(agy_ids, ["agy/gemini-4-hydrogen-low"])

    def test_runner_for_model_uses_metadata(self):
        config = {"models": {"custom/model": {"runner": "http"}}}
        self.assertEqual(model_registry.runner_for_model("custom/model", config), "http")
        self.assertEqual(model_registry.runner_for_model("agy/gemini-4-hydrogen-low", config), "agy")
        self.assertEqual(model_registry.runner_for_model("ollama/qwen2.5-coder:14b", config), "ollama")
        self.assertEqual(model_registry.runner_for_model("opencode-go/deepseek-v4.1-flash", config), "opencode")


class TestModelRoutingPolicy(unittest.TestCase):
    def test_explicit_candidates_respect_allow_fallbacks_false(self):
        config = {
            "persona_routing": {"builder": ["opencode-go/deepseek-v4.1-flash"]},
            "routing": {"prefer": "paid", "allow_fallbacks": False},
        }
        entries = model_registry.discover_models(
            config,
            raw_override={"opencode": ["opencode/deepseek-v4.1-flash-free"], "agy": [], "ollama": []},
        )
        self.assertEqual(
            model_registry.resolve_candidates("builder", config, entries=entries),
            ["opencode-go/deepseek-v4.1-flash"],
        )

    def test_explicit_first_then_policy_fallbacks(self):
        config = {
            "schema_version": 3,
            "persona_routing": {"builder": ["opencode-go/deepseek-v4.1-flash"]},
            "models": {"opencode-go/deepseek-v4.1-flash": {"tier": "paid"}},
            "routing": {
                "prefer": "paid",
                "allow_tiers": ["paid", "free", "local"],
                "allow_fallbacks": True,
            },
            "allow_local_llm": True,
        }
        raw = {
            "opencode": ["opencode-go/deepseek-v4.1-flash", "opencode/deepseek-v4.1-flash-free", "nvidia/unknown-model"],
            "agy": [],
            "ollama": ["ollama/qwen2.5-coder:14b"],
        }
        entries = model_registry.discover_models(config, raw_override=raw)
        candidates = model_registry.resolve_candidates("builder", config, entries=entries)
        self.assertEqual(
            candidates,
            [
                "opencode-go/deepseek-v4.1-flash",
                "opencode/deepseek-v4.1-flash-free",
                "ollama/qwen2.5-coder:14b",
            ],
        )

    def test_allow_tiers_filters_paid_models(self):
        config = {"routing": {"prefer": "free", "allow_tiers": ["free", "local"], "allow_fallbacks": True}, "allow_local_llm": True}
        entries = model_registry.discover_models(
            config,
            raw_override={
                "opencode": ["opencode-go/deepseek-v4.1-flash", "opencode/deepseek-v4.1-flash-free"],
                "agy": [],
                "ollama": ["ollama/qwen2.5-coder:14b"],
            },
        )
        candidates = model_registry.resolve_candidates("builder", config, entries=entries)
        self.assertEqual(candidates, ["opencode/deepseek-v4.1-flash-free", "ollama/qwen2.5-coder:14b"])

    def test_prefer_override_switches_policy(self):
        config = {
            "routing": {"prefer": "free", "allow_tiers": ["free", "local"], "allow_fallbacks": True},
            "models": {"opencode-go/deepseek-v4.1-flash": {"tier": "paid"}},
        }
        entries = model_registry.discover_models(
            config,
            raw_override={
                "opencode": ["opencode-go/deepseek-v4.1-flash", "opencode/deepseek-v4.1-flash-free"],
                "agy": [],
                "ollama": [],
            },
        )
        default_candidates = model_registry.resolve_candidates("builder", config, entries=entries)
        self.assertEqual(default_candidates, ["opencode/deepseek-v4.1-flash-free"])
        paid_candidates = model_registry.resolve_candidates(
            "builder", config, entries=entries, prefer_override="paid"
        )
        self.assertEqual(paid_candidates, ["opencode-go/deepseek-v4.1-flash"])

    def test_validate_models_reports_stale_config(self):
        config = {
            "routing": {"prefer": "free"},
            "persona_routing": {"builder": ["stale/model"]},
        }
        entries = model_registry.discover_models(
            config,
            raw_override={"opencode": ["opencode/deepseek-v4.1-flash-free"], "agy": [], "ollama": []},
        )
        warnings = model_registry.validate_models(config, entries)
        self.assertTrue(any("stale/model" in w for w in warnings))

    def test_cli_resolve_and_validate_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            os.makedirs(os.path.join(tmpdir, ".amase"), exist_ok=True)
            cfg_path = os.path.join(tmpdir, ".amase", "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "schema_version": 3,
                        "routing": {"prefer": "paid", "allow_fallbacks": False},
                        "persona_routing": {"builder": ["opencode-go/deepseek-v4.1-flash"]},
                        "models": {"opencode-go/deepseek-v4.1-flash": {"tier": "paid"}},
                    },
                    f,
                )
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = model_registry.main(["--repo", tmpdir, "resolve", "--role", "builder"])
            self.assertEqual(rc, 0)
            self.assertEqual(out.getvalue().strip(), "opencode-go/deepseek-v4.1-flash")

            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"schema_version": 2}, f)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                rc_bad = model_registry.main(["--repo", tmpdir, "resolve", "--role", "builder"])
            self.assertEqual(rc_bad, 2)
            self.assertIn("schema v2", err.getvalue())


if __name__ == "__main__":
    unittest.main()
