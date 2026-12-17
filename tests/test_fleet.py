import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import fleet


class TestFleetAgyUsage(unittest.TestCase):
    def setUp(self):
        fleet.LAST_USAGE.update({"tokens_in": 0, "tokens_out": 0, "model": ""})

    def test_parse_agy_json_output_single_json(self):
        payload = json.dumps({
            "response": "Task completed cleanly.",
            "usage": {
                "input_tokens": 1234,
                "output_tokens": 567,
            },
        })
        text, tin, tout = fleet.parse_agy_json_output(payload)
        self.assertEqual(text, "Task completed cleanly.")
        self.assertEqual(tin, 1234)
        self.assertEqual(tout, 567)

    def test_parse_agy_json_output_stream_json_step_updates(self):
        lines = [
            json.dumps({"event": "init", "init": {"model": "gemini-4-hydrogen-medium"}}),
            json.dumps({
                "event": "step_update",
                "step_update": {
                    "step_index": 1,
                    "state": "DONE",
                    "step_type": "agent_response",
                    "text": "First turn",
                    "usage": {"input_tokens": 1000, "output_tokens": 150},
                },
            }),
            json.dumps({
                "event": "step_update",
                "step_update": {
                    "step_index": 2,
                    "state": "DONE",
                    "step_type": "tool",
                    "tool_name": "read_file",
                },
            }),
            json.dumps({
                "event": "step_update",
                "step_update": {
                    "step_index": 3,
                    "state": "DONE",
                    "step_type": "agent_response",
                    "text": "Final answer",
                    "usage": {"input_tokens": 2500, "output_tokens": 350},
                },
            }),
        ]
        text, tin, tout = fleet.parse_agy_json_output("\n".join(lines))
        self.assertEqual(text, "Final answer")
        self.assertEqual(tin, 3500)
        self.assertEqual(tout, 500)

    def test_parse_agy_json_output_stream_json_prefers_result_usage(self):
        lines = [
            json.dumps({
                "event": "step_update",
                "step_update": {
                    "step_type": "agent_response",
                    "text": "Intermediate",
                    "usage": {"input_tokens": 500, "output_tokens": 50},
                },
            }),
            json.dumps({
                "event": "result",
                "result": {
                    "text": "Done",
                    "usage": {"input_tokens": 4200, "output_tokens": 610},
                },
            }),
        ]
        text, tin, tout = fleet.parse_agy_json_output("\n".join(lines))
        self.assertEqual(text, "Done")
        self.assertEqual(tin, 4200)
        self.assertEqual(tout, 610)

    def test_parse_agy_json_output_plain_text_fallback(self):
        text, tin, tout = fleet.parse_agy_json_output("  plain text response  ")
        self.assertEqual(text, "plain text response")
        self.assertEqual(tin, 0)
        self.assertEqual(tout, 0)

    @patch("fleet.subprocess.run")
    @patch("fleet.os.access", return_value=True)
    @patch("fleet.os.path.exists", return_value=True)
    def test_query_fleet_agy_pro_parses_json_and_updates_last_usage(self, _mock_exists, _mock_access, mock_run):
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = json.dumps({
            "result": "Verified response",
            "usage": {"input_tokens": 2048, "output_tokens": 256},
        })
        mock_run.return_value = mock_proc

        out = fleet.query_fleet(
            prompt="Check status",
            system_prompt="Be concise",
            model_hint="agy/gemini-4-hydrogen-medium",
        )

        self.assertEqual(out, "Verified response")
        usage = fleet.get_last_usage()
        self.assertEqual(usage["model"], "agy/gemini-4-hydrogen-medium")
        self.assertEqual(usage["tokens_in"], 2048)
        self.assertEqual(usage["tokens_out"], 256)

        called_cmd = mock_run.call_args[0][0]
        self.assertIn("--output-format", called_cmd)
        fmt_idx = called_cmd.index("--output-format")
        self.assertEqual(called_cmd[fmt_idx + 1], "json")

    def test_settle_script_parses_agy_log_and_skips_opencode_db_for_agy(self):
        settle_path = os.path.join(SCRIPTS_DIR, "settle-task.sh")
        with open(settle_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("parse_agy_json_output", content)
        self.assertIn('[[ "$META_MODEL" != agy/* ]]', content)

        # Verify bash syntax cleanly
        res = subprocess.run(["bash", "-n", settle_path], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)

        # Verify the agy log parsing snippet extracts tokens from a real stream-json log
        with tempfile.TemporaryDirectory() as tmpdir:
            log_file = os.path.join(tmpdir, ".amase-worker.log")
            with open(log_file, "w", encoding="utf-8") as lf:
                lf.write(json.dumps({
                    "event": "step_update",
                    "step_update": {
                        "step_type": "agent_response",
                        "usage": {"input_tokens": 7777, "output_tokens": 333},
                    },
                }) + "\n")

            with open(log_file, "r", encoding="utf-8") as lf:
                _, tin, tout = fleet.parse_agy_json_output(lf.read())
            self.assertEqual((tin, tout), (7777, 333))

    def test_fleet_config_path_renamed(self):
        repo_root = os.path.dirname(SCRIPTS_DIR)
        self.assertFalse(os.path.exists(os.path.join(repo_root, "config", "litellm-config.yaml")))
        self.assertTrue(os.path.isfile(os.path.join(repo_root, "config", "fleet.yaml")))

    def test_fleet_config_and_shards_include_kilo_mistral_opencode_zen(self):
        repo_root = os.path.dirname(SCRIPTS_DIR)
        fleet_yaml_path = os.path.join(repo_root, "config", "fleet.yaml")
        with open(fleet_yaml_path, "r", encoding="utf-8") as f:
            raw = f.read()

        self.assertIn("https://api.kilo.ai/api/gateway", raw)
        self.assertIn("os.environ/KILO_API_KEY", raw)
        self.assertIn("https://api.mistral.ai/v1", raw)
        self.assertIn("os.environ/MISTRAL_API_KEY", raw)
        self.assertIn("https://opencode.ai/zen/v1", raw)
        self.assertIn("os.environ/OPENCODE_ZEN_API_KEY", raw)
        self.assertEqual(fleet.FREE_MODELS, [])
        self.assertFalse(hasattr(fleet, "PROVIDER_SHARDS"))
        self.assertFalse(hasattr(fleet, "DEFAULT_PRO_MODEL"))


class _FakeHTTPResponse:
    def __init__(self, payload: dict):
        self._body = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestFleetDirectYamlDispatch(unittest.TestCase):
    def setUp(self):
        fleet.LAST_USAGE.update({"tokens_in": 0, "tokens_out": 0, "model": ""})

    def test_no_localhost_litellm_proxy_attribute(self):
        self.assertFalse(hasattr(fleet, "LITELLM_URL"))

    @patch("fleet.urllib.request.urlopen")
    def test_query_fleet_dispatches_directly_from_yaml(self, mock_urlopen):
        mock_urlopen.return_value = _FakeHTTPResponse({
            "choices": [{"message": {"content": "Direct OK"}}],
            "usage": {"prompt_tokens": 11, "completion_tokens": 7},
        })

        with patch.dict(os.environ, {"NVIDIA_API_KEY": "nvapi-test-123"}, clear=False):
            out = fleet.query_fleet(
                prompt="Ping",
                system_prompt="Be concise",
                model_hint="coding-fleet",
            )

        self.assertEqual(out, "Direct OK")
        req = mock_urlopen.call_args[0][0]
        self.assertEqual(req.full_url, "https://integrate.api.nvidia.com/v1/chat/completions")
        self.assertNotIn("localhost:4000", req.full_url)
        self.assertEqual(req.get_header("Authorization"), "Bearer nvapi-test-123")
        body = json.loads(req.data.decode("utf-8"))
        self.assertEqual(body["model"], "nvidia/nemotron-3.5-bolt-e4b")
        self.assertEqual(fleet.get_last_usage(), {
            "tokens_in": 11,
            "tokens_out": 7,
            "model": "coding-fleet",
        })

    @patch("fleet.urllib.request.urlopen")
    def test_query_fleet_yaml_resolves_alias_and_falls_back(self, mock_urlopen):
        mock_urlopen.side_effect = [
            fleet.urllib.error.URLError("nvidia down"),
            _FakeHTTPResponse({
                "choices": [{"message": {"content": "GitHub Fallback OK"}}],
                "usage": {"prompt_tokens": 20, "completion_tokens": 10},
            }),
        ]

        with patch.dict(
            os.environ,
            {"NVIDIA_API_KEY": "nvapi-test-123", "GITHUB_TOKEN": "ghp_test_456"},
            clear=False,
        ):
            out = fleet.query_fleet_yaml(prompt="Hello", model_hint="gpt-4o")

        self.assertEqual(out, "GitHub Fallback OK")
        self.assertEqual(mock_urlopen.call_count, 2)
        first_req = mock_urlopen.call_args_list[0][0][0]
        second_req = mock_urlopen.call_args_list[1][0][0]
        self.assertEqual(first_req.full_url, "https://integrate.api.nvidia.com/v1/chat/completions")
        self.assertEqual(second_req.full_url, "https://models.github.ai/inference/chat/completions")
        self.assertEqual(second_req.get_header("Authorization"), "Bearer ghp_test_456")
        second_body = json.loads(second_req.data.decode("utf-8"))
        self.assertEqual(second_body["model"], "openai/gpt-4o-mini")

    @patch("fleet.urllib.request.urlopen")
    def test_query_fleet_yaml_groq_and_openrouter_endpoints(self, mock_urlopen):
        mock_urlopen.return_value = _FakeHTTPResponse({
            "choices": [{"message": {"content": "OK"}}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 2},
        })

        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test"}, clear=False):
            out = fleet.query_fleet_yaml(prompt="Hi", model_hint="scout-fleet")
        self.assertEqual(out, "OK")
        req = mock_urlopen.call_args[0][0]
        self.assertEqual(req.full_url, "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(json.loads(req.data.decode("utf-8"))["model"], "openai/gpt-oss-120b")

        mock_urlopen.reset_mock()
        with patch.dict(os.environ, {"OPEN_ROUTER_API_KEY": "or_test"}, clear=False):
            out = fleet.query_fleet_yaml(prompt="Hi", model_hint="openrouter-fleet")
        self.assertEqual(out, "OK")
        req = mock_urlopen.call_args[0][0]
        self.assertEqual(req.full_url, "https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(json.loads(req.data.decode("utf-8"))["model"], "openrouter/free")

    @patch("fleet.urllib.request.urlopen")
    def test_query_fleet_yaml_kilo_mistral_opencode_zen(self, mock_urlopen):
        mock_urlopen.return_value = _FakeHTTPResponse({
            "choices": [{"message": {"content": "Shard OK"}}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 1},
        })

        cases = [
            ("kilo-fleet", "KILO_API_KEY", "kilo_key", "https://api.kilo.ai/api/gateway/chat/completions", "kilo/auto-free"),
            ("mistral-fleet", "MISTRAL_API_KEY", "mistral_key", "https://api.mistral.ai/v1/chat/completions", "mistral-small-latest"),
            ("opencode-zen-fleet", "OPENCODE_ZEN_API_KEY", "zen_key", "https://opencode.ai/zen/v1/chat/completions", "nemotron-3.5-lightning-free"),
        ]
        for hint, env_var, env_val, expected_url, expected_model in cases:
            mock_urlopen.reset_mock()
            with patch.dict(os.environ, {env_var: env_val}, clear=False):
                out = fleet.query_fleet_yaml(prompt="Ping", model_hint=hint)
            self.assertEqual(out, "Shard OK")
            req = mock_urlopen.call_args[0][0]
            self.assertEqual(req.full_url, expected_url)
            self.assertEqual(req.get_header("Authorization"), f"Bearer {env_val}")
            self.assertEqual(json.loads(req.data.decode("utf-8"))["model"], expected_model)

    def test_parse_fleet_yaml_fallback_parses_config(self):
        repo_root = os.path.dirname(SCRIPTS_DIR)
        with open(os.path.join(repo_root, "config", "fleet.yaml"), "r", encoding="utf-8") as f:
            raw = f.read()
        parsed = fleet._parse_fleet_yaml_fallback(raw)
        names = [m["model_name"] for m in parsed["model_list"]]
        self.assertIn("coding-fleet", names)
        self.assertIn("kilo-fleet", names)
        self.assertEqual(parsed["router_settings"]["model_group_alias"]["gpt-4o"], "coding-fleet")

    def test_load_fleet_config_prefers_user_override_with_repo_fallback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            user_cfg = os.path.join(tmpdir, "user_fleet.yaml")
            repo_cfg = os.path.join(tmpdir, "repo_fleet.yaml")
            env_cfg = os.path.join(tmpdir, "env_fleet.yaml")
            with open(user_cfg, "w", encoding="utf-8") as f:
                f.write("model_list:\n  - model_name: user-model\n")
            with open(repo_cfg, "w", encoding="utf-8") as f:
                f.write("model_list:\n  - model_name: repo-model\n")
            with open(env_cfg, "w", encoding="utf-8") as f:
                f.write("model_list:\n  - model_name: env-model\n")

            env_clean = {k: v for k, v in os.environ.items() if k != "AMASE_FLEET_CONFIG"}
            with patch.dict(os.environ, env_clean, clear=True):
                with patch.object(fleet, "USER_FLEET_CONFIG_PATH", user_cfg), \
                     patch.object(fleet, "FLEET_CONFIG_PATH", repo_cfg):
                    cfg = fleet.load_fleet_config()
                    self.assertEqual(cfg["model_list"][0]["model_name"], "user-model")

                with patch.object(fleet, "USER_FLEET_CONFIG_PATH", os.path.join(tmpdir, "missing.yaml")), \
                     patch.object(fleet, "FLEET_CONFIG_PATH", repo_cfg):
                    cfg = fleet.load_fleet_config()
                    self.assertEqual(cfg["model_list"][0]["model_name"], "repo-model")

            with patch.dict(os.environ, {"AMASE_FLEET_CONFIG": env_cfg}, clear=False):
                with patch.object(fleet, "USER_FLEET_CONFIG_PATH", user_cfg), \
                     patch.object(fleet, "FLEET_CONFIG_PATH", repo_cfg):
                    cfg = fleet.load_fleet_config()
                    self.assertEqual(cfg["model_list"][0]["model_name"], "env-model")


class TestFleetRegistryRouting(unittest.TestCase):
    def setUp(self):
        fleet.LAST_USAGE.update({"tokens_in": 0, "tokens_out": 0, "model": ""})

    def test_query_fleet_uses_v3_role_routing_and_opencode_adapter(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            amase_dir = os.path.join(tmpdir, ".amase")
            os.makedirs(amase_dir, exist_ok=True)
            with open(os.path.join(amase_dir, "config.json"), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "schema_version": 3,
                        "routing": {"prefer": "paid", "allow_fallbacks": False},
                        "persona_routing": {"pm": ["opencode-go/deepseek-v4.1-flash"]},
                        "models": {"opencode-go/deepseek-v4.1-flash": {"tier": "paid"}},
                    },
                    f,
                )
            old_cwd = os.getcwd()
            os.chdir(tmpdir)
            try:
                mock_proc = MagicMock(returncode=0, stdout="planned ok", stderr="")
                with patch.object(fleet, "OPENCODE_BIN", "/bin/true"), \
                     patch("os.path.exists", return_value=True), \
                     patch("os.access", return_value=True), \
                     patch("fleet.subprocess.run", return_value=mock_proc) as mock_run:
                    out = fleet.query_fleet("Plan tasks", role="pm")
                self.assertEqual(out, "planned ok")
                cmd = mock_run.call_args[0][0]
                self.assertIn("opencode-go/deepseek-v4.1-flash", cmd)
                self.assertEqual(fleet.get_last_usage()["model"], "opencode-go/deepseek-v4.1-flash")
            finally:
                os.chdir(old_cwd)

    def test_query_fleet_rejects_v2_config(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            amase_dir = os.path.join(tmpdir, ".amase")
            os.makedirs(amase_dir, exist_ok=True)
            with open(os.path.join(amase_dir, "config.json"), "w", encoding="utf-8") as f:
                json.dump({"schema_version": 2, "model_tier": "pro"}, f)
            old_cwd = os.getcwd()
            os.chdir(tmpdir)
            try:
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    out = fleet.query_fleet("ping", role="pm")
                self.assertEqual(out, "")
                self.assertIn("schema v2", err.getvalue())
            finally:
                os.chdir(old_cwd)


class TestFleetBinaryResolution(unittest.TestCase):
    def test_resolve_bin_prefers_env_var(self):
        with patch.dict(os.environ, {"AGY_BIN": "/custom/bin/agy"}, clear=False):
            with patch("shutil.which", return_value="/usr/bin/agy") as mock_which:
                self.assertEqual(fleet._resolve_bin("AGY_BIN", "agy", "~/.local/bin/agy"), "/custom/bin/agy")
                mock_which.assert_not_called()

    def test_resolve_bin_uses_shutil_which(self):
        env = {k: v for k, v in os.environ.items() if k != "OPENCODE_BIN"}
        with patch.dict(os.environ, env, clear=True):
            with patch("shutil.which", return_value="/usr/local/bin/opencode"):
                self.assertEqual(
                    fleet._resolve_bin("OPENCODE_BIN", "opencode", "~/.bun/bin/opencode"),
                    "/usr/local/bin/opencode",
                )

    def test_resolve_bin_falls_back_to_expanduser(self):
        env = {k: v for k, v in os.environ.items() if k != "AGY_BIN"}
        env["HOME"] = "/tmp/otheruser"
        with patch.dict(os.environ, env, clear=True):
            with patch("shutil.which", return_value=None):
                resolved = fleet._resolve_bin("AGY_BIN", "agy", "~/.local/bin/agy")
                self.assertEqual(resolved, "/tmp/otheruser/.local/bin/agy")
                self.assertNotIn("/home/joao", resolved)

    def test_get_models_calls_agy_models(self):
        mock_res = MagicMock(returncode=0, stdout=json.dumps([{"model": "gemini-pro"}]))
        with patch.object(fleet, "_load_cache", return_value=None), \
             patch.object(fleet, "_save_cache"), \
             patch.object(fleet, "_resolve_bin", return_value="/usr/bin/agy"), \
             patch("os.path.exists", return_value=True), \
             patch("os.access", return_value=True), \
             patch("subprocess.run", return_value=mock_res) as mock_run:
            models = fleet.get_models()
            self.assertIn("gemini-pro", models)
            mock_run.assert_called_once_with(
                ["/usr/bin/agy", "models", "--output-format", "json"],
                capture_output=True, text=True, timeout=15,
            )

    def test_get_models_returns_cached_without_discovery(self):
        with patch.object(fleet, "_load_cache", return_value=["cached-model-1"]), \
             patch("subprocess.run") as mock_run:
            models = fleet.get_models()
            self.assertEqual(models, ["cached-model-1"])
            mock_run.assert_not_called()

    def test_get_models_deduplicates_and_falls_back_to_free_models(self):
        first_free = fleet.FREE_MODELS[0] if fleet.FREE_MODELS else "opencode/big-pickle"
        mock_res = MagicMock(
            returncode=0,
            stdout=json.dumps([{"model": first_free}, {"name": "custom-agy-model"}]),
        )
        with patch.object(fleet, "_load_cache", return_value=None), \
             patch.object(fleet, "_save_cache") as mock_save, \
             patch.object(fleet, "_resolve_bin", return_value="/usr/bin/agy"), \
             patch("os.path.exists", return_value=True), \
             patch("os.access", return_value=True), \
             patch("subprocess.run", return_value=mock_res):
            models = fleet.get_models()
            self.assertIn("custom-agy-model", models)
            self.assertEqual(models.count(first_free), 1)
            mock_save.assert_called_once_with(models)


if __name__ == "__main__":
    unittest.main()
