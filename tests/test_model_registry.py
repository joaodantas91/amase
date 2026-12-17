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


class TestModelVariantsAndMetadata(unittest.TestCase):
    def test_variant_reference_and_default_availability(self):
        config = {
            "schema_version": 3,
            "routing": {"prefer": "paid", "allow_fallbacks": False},
            "persona_routing": {"builder": ["opencode-go/deepseek-v4.1-flash#high"]},
            "models": {"opencode-go/deepseek-v4.1-flash": {"tier": "paid"}},
        }
        entries = model_registry.discover_models(
            config,
            raw_override={
                "runners": {"opencode": ["opencode-go/deepseek-v4.1-flash"], "agy": [], "ollama": []},
                "metadata": {
                    "opencode-go/deepseek-v4.1-flash": {
                        "name": "DeepSeek V4.1 Flash 1214",
                        "variants": ["low", "high", "max"],
                        "cost": {"input": 0.15, "output": 0.6},
                        "context": 1000000,
                        "capabilities": ["tools", "reasoning"],
                    }
                },
            },
        )
        by_id = {e["id"]: e for e in entries}
        base = by_id["opencode-go/deepseek-v4.1-flash"]
        self.assertEqual(base["tier"], "paid")
        self.assertEqual(base["variants"], ["low", "high", "max"])
        self.assertEqual(base["context"], 1000000)
        variant = by_id["opencode-go/deepseek-v4.1-flash#high"]
        self.assertEqual(variant["base_id"], "opencode-go/deepseek-v4.1-flash")
        self.assertEqual(variant["variant"], "high")
        self.assertTrue(variant["available"])
        self.assertEqual(model_registry.runner_for_model("opencode-go/deepseek-v4.1-flash#high", config), "opencode")
        self.assertEqual(model_registry.resolve_candidates("builder", config, entries=entries), ["opencode-go/deepseek-v4.1-flash#high"])

    def test_cost_derived_tier_classification(self):
        zero = model_registry.build_entry("opencode-go/beam-contributor", metadata={"cost": {"input": 0, "output": 0}})
        self.assertEqual(zero["tier"], "free")
        paid = model_registry.build_entry("opencode-go/deepseek-v4.1-flash", metadata={"cost": {"input": 0.15, "output": 0.6}})
        self.assertEqual(paid["tier"], "paid")
        # Explicit metadata tier still wins over cost inference
        override = model_registry.build_entry(
            "custom/model", metadata={"tier": "free", "cost": {"input": 1, "output": 2}}
        )
        self.assertEqual(override["tier"], "free")

    def test_validate_rejects_unsupported_variant(self):
        config = {
            "schema_version": 3,
            "persona_routing": {"builder": ["opencode-go/deepseek-v4.1-flash#extreme"]},
        }
        entries = model_registry.discover_models(
            config,
            raw_override={
                "runners": {"opencode": ["opencode-go/deepseek-v4.1-flash"], "agy": [], "ollama": []},
                "metadata": {
                    "opencode-go/deepseek-v4.1-flash": {
                        "variants": ["low", "high", "max"],
                        "cost": {"input": 0.15, "output": 0.6},
                    }
                },
            },
        )
        warnings = model_registry.validate_models(config, entries)
        self.assertTrue(any("unsupported variant 'extreme'" in w for w in warnings))

    def test_extract_opencode_metadata_from_api_row(self):
        row = {
            "id": "deepseek-v4.1-flash",
            "modelID": "deepseek-v4.1-flash",
            "providerID": "opencode-go",
            "type": "chat",
            "name": "DeepSeek V4.1 Flash 1214",
            "enabled": True,
            "capabilities": {"tools": True, "input": ["text", "image"], "output": ["text"]},
            "variants": [{"id": "low"}, {"id": "high"}, {"id": "max"}],
            "cost": [{"input": 0.15, "output": 0.6, "cache": {"read": 0.003, "write": 0}}],
            "limit": {"context": 1000000, "output": 384000},
            "status": "active",
        }
        parsed = model_registry._extract_opencode_metadata(row)
        self.assertIsNotNone(parsed)
        model_id, meta = parsed
        self.assertEqual(model_id, "opencode-go/deepseek-v4.1-flash")
        self.assertEqual(meta["variants"], ["low", "high", "max"])
        self.assertEqual(meta["cost"]["input"], 0.15)
        self.assertEqual(meta["context"], 1000000)
        self.assertIn("tools", meta["capabilities"])
        self.assertIn("vision", meta["capabilities"])
        self.assertIn("reasoning", meta["capabilities"])

    def test_paid_fallbacks_sort_by_cost(self):
        config = {
            "schema_version": 3,
            "routing": {"prefer": "paid", "allow_tiers": ["paid"], "allow_fallbacks": True},
        }
        entries = model_registry.discover_models(
            config,
            raw_override={
                "runners": {
                    "opencode": [
                        "opencode-go/gemini-4-argon",
                        "opencode-go/deepseek-v4.1-flash",
                        "opencode-go/claude-haiku-5-5",
                    ],
                    "agy": [],
                    "ollama": [],
                },
                "metadata": {
                    "opencode-go/gemini-4-argon": {"cost": {"input": 4, "output": 20}},
                    "opencode-go/deepseek-v4.1-flash": {"cost": {"input": 0.15, "output": 0.6}},
                    "opencode-go/claude-haiku-5-5": {"cost": {"input": 0.1, "output": 0.5}},
                },
            },
        )
        candidates = model_registry.resolve_candidates("builder", config, entries=entries)
        self.assertEqual(
            candidates,
            [
                "opencode-go/claude-haiku-5-5",
                "opencode-go/deepseek-v4.1-flash",
                "opencode-go/gemini-4-argon",
            ],
        )

    def test_estimate_cost_and_cli_filters(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            os.makedirs(os.path.join(tmpdir, ".amase"), exist_ok=True)
            cfg_path = os.path.join(tmpdir, ".amase", "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "schema_version": 3,
                        "routing": {"prefer": "paid"},
                        "models": {
                            "opencode-go/deepseek-v4.1-flash": {
                                "tier": "paid",
                                "cost": {"input": 0.15, "output": 0.6},
                                "variants": ["low", "high", "max"],
                            }
                        },
                    },
                    f,
                )
            cache_file = os.path.join(tmpdir, "cache.json")
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "version": 2,
                        "expires_at": 9999999999,
                        "runners": {"opencode": ["opencode-go/deepseek-v4.1-flash", "opencode/deepseek-v4.1-flash-free"], "agy": [], "ollama": []},
                        "metadata": {},
                    },
                    f,
                )
            with patch.dict(os.environ, {"AMASE_MODEL_CACHE_FILE": cache_file}):
                cost = model_registry.estimate_cost_usd("opencode-go/deepseek-v4.1-flash#high", 1_000_000, 500_000, {"models": {"opencode-go/deepseek-v4.1-flash": {"cost": {"input": 0.15, "output": 0.6}}}})
                self.assertAlmostEqual(cost, 0.45)
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    rc = model_registry.main(["--repo", tmpdir, "list", "--tier", "free"])
                self.assertEqual(rc, 0)
                self.assertIn("opencode/deepseek-v4.1-flash-free", out.getvalue())
                self.assertNotIn("opencode-go/deepseek-v4.1-flash [", out.getvalue())
                out_paid = io.StringIO()
                with contextlib.redirect_stdout(out_paid):
                    rc_paid = model_registry.main(["--repo", tmpdir, "list", "--provider", "opencode-go"])
                self.assertEqual(rc_paid, 0)
                self.assertIn("efforts=low/high/max", out_paid.getvalue())
                self.assertIn("cost=$0.15/$0.6", out_paid.getvalue())


class TestPolicyFilters(unittest.TestCase):
    def test_allow_providers_and_non_tool_filter(self):
        config = {
            "schema_version": 3,
            "routing": {
                "prefer": "paid",
                "allow_tiers": ["paid"],
                "allow_providers": ["opencode-go"],
                "allow_fallbacks": True,
            },
        }
        entries = model_registry.discover_models(
            config,
            raw_override={
                "runners": {
                    "opencode": [
                        "opencode-go/deepseek-v4.1-flash",
                        "openrouter/scaledown/extract",
                        "openrouter/cheap/model",
                    ],
                    "agy": [],
                    "ollama": [],
                },
                "metadata": {
                    "opencode-go/deepseek-v4.1-flash": {"cost": {"input": 0.15, "output": 0.6}, "tool_call": True},
                    "openrouter/scaledown/extract": {"cost": {"input": 0.04, "output": 0}, "tool_call": False},
                    "openrouter/cheap/model": {"cost": {"input": 0.01, "output": 0.01}, "tool_call": True},
                },
            },
        )
        candidates = model_registry.resolve_candidates("builder", config, entries=entries)
        self.assertEqual(candidates, ["opencode-go/deepseek-v4.1-flash"])

    def test_non_tool_models_excluded_from_auto_pool(self):
        config = {"schema_version": 3, "routing": {"prefer": "paid", "allow_tiers": ["paid"], "allow_fallbacks": True}}
        entries = model_registry.discover_models(
            config,
            raw_override={
                "runners": {"opencode": ["openrouter/extract", "openrouter/coder"], "agy": [], "ollama": []},
                "metadata": {
                    "openrouter/extract": {"cost": {"input": 0.01, "output": 0}, "tool_call": False},
                    "openrouter/coder": {"cost": {"input": 0.1, "output": 0.2}, "tool_call": True},
                },
            },
        )
        self.assertEqual(model_registry.resolve_candidates("builder", config, entries=entries), ["openrouter/coder"])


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
