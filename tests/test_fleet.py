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

        self.assertIn("kilo/auto-free", fleet.PROVIDER_SHARDS)
        self.assertIn("mistral/mistral-small-latest", fleet.PROVIDER_SHARDS)
        self.assertIn("opencode-zen/nemotron-3.5-lightning-free", fleet.PROVIDER_SHARDS)


if __name__ == "__main__":
    unittest.main()
