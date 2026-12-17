import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(REPO_ROOT, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import doctor


class TestDoctorEnvironmentChecks(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp_dir.cleanup()

    # 1. Git checks
    def test_check_git_in_valid_repo(self):
        status, detail = doctor.check_git(REPO_ROOT)
        self.assertEqual(status, "PASS")
        self.assertIn("Valid repository", detail)

    def test_check_git_not_in_worktree(self):
        non_repo_dir = self.temp_dir.name
        status, detail = doctor.check_git(non_repo_dir)
        self.assertEqual(status, "WARN")
        self.assertIn("Not inside a git repository", detail)

    @patch("shutil.which", return_value=None)
    def test_check_git_no_binary(self, _mock_which):
        status, detail = doctor.check_git(self.temp_dir.name)
        self.assertEqual(status, "FAIL")
        self.assertIn("Git is not installed", detail)

    @patch("subprocess.run", side_effect=RuntimeError("command timeout"))
    @patch("shutil.which", return_value="/usr/bin/git")
    def test_check_git_exception(self, _mock_which, _mock_run):
        status, detail = doctor.check_git(self.temp_dir.name)
        self.assertEqual(status, "FAIL")
        self.assertIn("Git check failed", detail)

    # 2. Python checks
    def test_check_python_current_runtime(self):
        status, detail = doctor.check_python()
        if sys.version_info.major >= 3 and sys.version_info.minor >= 10:
            self.assertEqual(status, "PASS")
            self.assertIn("Python 3.", detail)
        else:
            self.assertEqual(status, "WARN")

    def test_check_python_outdated_warning(self):
        import collections
        VersionInfo = collections.namedtuple("VersionInfo", ["major", "minor", "micro", "releaselevel", "serial"])
        legacy_version = VersionInfo(3, 8, 5, "final", 0)
        with patch.object(sys, "version_info", legacy_version):
            status, detail = doctor.check_python()
            self.assertEqual(status, "WARN")
            self.assertIn("Recommended: Python 3.10+", detail)

    # 3. OpenCode binary check
    def test_check_opencode_present(self):
        fake_bin = os.path.join(self.temp_dir.name, "opencode")
        with open(fake_bin, "w") as f:
            f.write("#!/bin/sh\nexit 0\n")
        os.chmod(fake_bin, 0o755)

        with patch.dict(os.environ, {"OPENCODE_BIN": fake_bin}):
            status, detail = doctor.check_opencode()
            self.assertEqual(status, "PASS")
            self.assertIn(fake_bin, detail)

    def test_check_opencode_missing(self):
        non_existent = os.path.join(self.temp_dir.name, "nonexistent_opencode")
        with patch.dict(os.environ, {"OPENCODE_BIN": non_existent}), \
             patch("shutil.which", return_value=None):
            status, detail = doctor.check_opencode()
            self.assertEqual(status, "WARN")
            self.assertIn("OpenCode CLI not found", detail)

    # 4. OpenCode SQLite safety checks
    def test_check_opencode_db_missing(self):
        missing_db = os.path.join(self.temp_dir.name, "missing.db")
        status, detail = doctor.check_opencode_db(db_path=missing_db)
        self.assertEqual(status, "WARN")
        self.assertIn("OpenCode DB not found", detail)

    def test_check_opencode_db_valid_sqlite_tuning(self):
        db_path = os.path.join(self.temp_dir.name, "test_opencode.db")
        conn = sqlite3.connect(db_path)
        conn.execute("CREATE TABLE test (id INTEGER PRIMARY KEY);")
        conn.commit()
        conn.close()

        status, detail = doctor.check_opencode_db(db_path=db_path)
        self.assertEqual(status, "PASS")
        self.assertIn("OpenCode SQLite tuned (WAL", detail)
        self.assertIn("busy_timeout=10000ms", detail)

    def test_check_opencode_db_error_handling(self):
        # A directory path where an sqlite file is expected causes sqlite3.connect error
        bad_dir = os.path.join(self.temp_dir.name, "bad_db_dir")
        os.makedirs(bad_dir, exist_ok=True)
        status, detail = doctor.check_opencode_db(db_path=bad_dir)
        self.assertEqual(status, "WARN")
        self.assertIn("OpenCode DB check failed", detail)

    # 5. Systemd inhibit check
    @patch("shutil.which", return_value="/usr/bin/systemd-inhibit")
    def test_check_systemd_inhibit_present(self, _mock_which):
        status, detail = doctor.check_systemd_inhibit()
        self.assertEqual(status, "PASS")
        self.assertIn("systemd-inhibit ready", detail)

    @patch("shutil.which", return_value=None)
    def test_check_systemd_inhibit_absent(self, _mock_which):
        status, detail = doctor.check_systemd_inhibit()
        self.assertEqual(status, "WARN")
        self.assertIn("systemd-inhibit not found", detail)

    # 6. Terminal tab / Multiplexer check
    def test_check_terminal_tab_with_ptyxis_and_display(self):
        with patch("shutil.which", return_value="/usr/bin/ptyxis"), \
             patch("os.path.exists", return_value=True), \
             patch.dict(os.environ, {"DISPLAY": ":0", "WAYLAND_DISPLAY": ""}):
            status, detail = doctor.check_terminal_tab()
            self.assertEqual(status, "PASS")
            self.assertIn("Ptyxis terminal tab multiplexer ready", detail)

    def test_check_terminal_tab_headless(self):
        env_without_display = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
        with patch.dict(os.environ, env_without_display, clear=True):
            status, detail = doctor.check_terminal_tab()
            self.assertEqual(status, "PASS")
            self.assertIn("Headless environment detected", detail)

    def test_check_terminal_tab_display_without_ptyxis(self):
        with patch("shutil.which", return_value=None), \
             patch("os.path.exists", return_value=False), \
             patch.dict(os.environ, {"DISPLAY": ":0", "WAYLAND_DISPLAY": ""}):
            status, detail = doctor.check_terminal_tab()
            self.assertEqual(status, "WARN")
            self.assertIn("Ptyxis terminal not found", detail)

    # 8. Model fleet API keys check
    def test_check_api_keys_from_env(self):
        env_keys = {
            "NVIDIA_API_KEY": "nv-test-key",
            "GROQ_API_KEY": "gsk-test-key",
            "OPEN_ROUTER_API_KEY": "",
        }
        with patch.dict(os.environ, env_keys, clear=False):
            status, detail = doctor.check_api_keys(self.temp_dir.name)
            self.assertEqual(status, "PASS")
            self.assertIn("NVIDIA_API_KEY", detail)
            self.assertIn("GROQ_API_KEY", detail)

    def test_check_api_keys_new_providers_from_env(self):
        env_keys = {
            "KILO_API_KEY": "kilo-test-key",
            "MISTRAL_API_KEY": "mistral-test-key",
            "OPENCODE_ZEN_API_KEY": "oc-test-key",
        }
        with patch.dict(os.environ, env_keys, clear=True):
            status, detail = doctor.check_api_keys(self.temp_dir.name)
            self.assertEqual(status, "PASS")
            self.assertIn("KILO_API_KEY", detail)
            self.assertIn("MISTRAL_API_KEY", detail)
            self.assertIn("OPENCODE_ZEN_API_KEY", detail)

    def test_check_api_keys_from_env_file(self):
        env_content = "NVIDIA_API_KEY=nv-sample\nGROQ_API_KEY=your_key_here\nKILO_API_KEY=kilo-sample\nMISTRAL_API_KEY=\"\"\n"
        with open(os.path.join(self.temp_dir.name, ".env"), "w") as f:
            f.write(env_content)

        all_keys = (
            "NVIDIA_API_KEY",
            "GROQ_API_KEY",
            "OPEN_ROUTER_API_KEY",
            "GEMINI_API_KEY",
            "OPEN_AI_API_KEY",
            "KILO_API_KEY",
            "MISTRAL_API_KEY",
            "OPENCODE_ZEN_API_KEY",
        )
        clean_env = {k: v for k, v in os.environ.items() if k not in all_keys}
        with patch.dict(os.environ, clean_env, clear=True):
            status, detail = doctor.check_api_keys(self.temp_dir.name)
            self.assertEqual(status, "PASS")
            self.assertIn("NVIDIA_API_KEY", detail)
            self.assertIn("KILO_API_KEY", detail)
            self.assertNotIn("MISTRAL_API_KEY", detail)

    def test_check_api_keys_missing(self):
        all_keys = (
            "NVIDIA_API_KEY",
            "GROQ_API_KEY",
            "OPEN_ROUTER_API_KEY",
            "GEMINI_API_KEY",
            "OPEN_AI_API_KEY",
            "KILO_API_KEY",
            "MISTRAL_API_KEY",
            "OPENCODE_ZEN_API_KEY",
        )
        clean_env = {k: v for k, v in os.environ.items() if k not in all_keys}
        with patch.dict(os.environ, clean_env, clear=True):
            status, detail = doctor.check_api_keys(self.temp_dir.name)
            self.assertEqual(status, "WARN")
            self.assertIn("No API keys found", detail)

    # 9. GitHub models connector check
    def test_check_github_models_with_env_token(self):
        with patch.dict(os.environ, {"GITHUB_TOKEN": "ghp_validtoken"}):
            status, detail = doctor.check_github_models()
            self.assertEqual(status, "PASS")
            self.assertIn("GitHub token detected", detail)

    def test_check_github_models_via_gh_cli(self):
        clean_env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_TOKEN", "GH_TOKEN")}
        with patch.dict(os.environ, clean_env, clear=True), \
             patch("subprocess.check_output", return_value="gho_from_cli"):
            status, detail = doctor.check_github_models()
            self.assertEqual(status, "PASS")
            self.assertIn("gh CLI", detail)

    def test_check_github_models_missing(self):
        clean_env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_TOKEN", "GH_TOKEN")}
        with patch.dict(os.environ, clean_env, clear=True), \
             patch("subprocess.check_output", side_effect=Exception("not logged in")):
            status, detail = doctor.check_github_models()
            self.assertEqual(status, "WARN")
            self.assertIn("No GitHub token found", detail)

    # 10. Local Ollama engine check
    @patch("urllib.request.urlopen")
    def test_check_ollama_online_with_models(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"models": [{"name": "qwen2.5-coder:14b"}]}).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp
        mock_urlopen.return_value = mock_resp

        status, detail = doctor.check_ollama("http://localhost:11434")
        self.assertEqual(status, "PASS")
        self.assertIn("Local Ollama online", detail)
        self.assertIn("qwen2.5-coder:14b", detail)

    @patch("urllib.request.urlopen")
    def test_check_ollama_online_no_models(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"models": []}).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp
        mock_urlopen.return_value = mock_resp

        status, detail = doctor.check_ollama("http://localhost:11434")
        self.assertEqual(status, "WARN")
        self.assertIn("no models downloaded yet", detail)

    @patch("urllib.request.urlopen", side_effect=Exception("Connection refused"))
    def test_check_ollama_offline(self, _mock_urlopen):
        status, detail = doctor.check_ollama("http://localhost:11434")
        self.assertEqual(status, "WARN")
        self.assertIn("Local Ollama offline", detail)

    # 11. Governance checks
    def test_check_governance_uninitialized(self):
        status, detail = doctor.check_governance(self.temp_dir.name)
        self.assertEqual(status, "WARN")
        self.assertIn("Project not initialized for AMASE", detail)

    def test_check_governance_rejects_legacy_schema(self):
        amase_dir = os.path.join(self.temp_dir.name, ".amase")
        os.makedirs(amase_dir, exist_ok=True)
        with open(os.path.join(amase_dir, "config.json"), "w") as f:
            json.dump({"schema_version": 2}, f)

        status, detail = doctor.check_governance(self.temp_dir.name)
        self.assertEqual(status, "WARN")
        self.assertIn("Unsupported config schema v2", detail)
        self.assertIn("no automatic v2 migration", detail)

    def test_check_governance_valid_v3(self):
        amase_dir = os.path.join(self.temp_dir.name, ".amase")
        os.makedirs(amase_dir, exist_ok=True)
        with open(os.path.join(amase_dir, "config.json"), "w") as f:
            json.dump({"schema_version": 3, "routing": {"prefer": "paid"}}, f)
        with open(os.path.join(amase_dir, "scope.md"), "w") as f:
            f.write("# Scope\n")
        with open(os.path.join(amase_dir, "test-gate.sh"), "w") as f:
            f.write("#!/bin/bash\nexit 0\n")

        status, detail = doctor.check_governance(self.temp_dir.name)
        self.assertEqual(status, "PASS")
        self.assertIn("schema v3", detail)

    def test_check_governance_heal_invokes_script(self):
        amase_dir = os.path.join(self.temp_dir.name, ".amase")
        os.makedirs(amase_dir, exist_ok=True)
        with patch("subprocess.run") as mock_run:
            status, detail = doctor.check_governance(self.temp_dir.name, heal=True)
            self.assertEqual(status, "PASS")
            self.assertIn("auto-healed to schema v3", detail)
            mock_run.assert_called_once()

    # 12. Full health check list aggregation
    def test_get_health_checks_returns_all_components(self):
        self.assertFalse(hasattr(doctor, "check_litellm"))
        checks = doctor.get_health_checks(REPO_ROOT)
        self.assertEqual(len(checks), 11)
        check_names = [name for name, _ in checks]
        expected_names = [
            "Git Version & Worktrees",
            "Python Runtime",
            "OpenCode CLI Tool",
            "OpenCode SQLite Safety",
            "Terminal Multiplexer",
            "Model Fleet API Keys",
            "GitHub Models Connector",
            "Local Ollama Engine",
            "Sleep Inhibition (systemd)",
            "Project Governance",
            "Model Routing",
        ]
        self.assertEqual(check_names, expected_names)

    # 13. CLI execution tests
    def test_doctor_help_cli_exits_0(self):
        res = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS_DIR, "doctor.py"), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("AMASE Environment & Prerequisite Health Check", res.stdout)
        self.assertIn("--heal", res.stdout)

    def test_doctor_main_execution_success(self):
        fake_checks = [
            ("Git Version & Worktrees", ("PASS", "git version 2.40")),
            ("Python Runtime", ("PASS", "Python 3.11.0")),
        ]
        with patch("doctor.get_health_checks", return_value=fake_checks), \
             patch("sys.stdout", new_callable=io.StringIO) as mock_out:
            with self.assertRaises(SystemExit) as cm:
                doctor.main([self.temp_dir.name])
            self.assertEqual(cm.exception.code, 0)
            output = mock_out.getvalue()
            self.assertIn("2 passed", output)
            self.assertIn("0 warnings", output)
            self.assertIn("0 failures", output)

    def test_doctor_main_execution_failure_exits_1(self):
        fake_checks = [
            ("Git Version & Worktrees", ("FAIL", "Git not found")),
        ]
        with patch("doctor.get_health_checks", return_value=fake_checks), \
             patch("sys.stdout", new_callable=io.StringIO) as mock_out:
            with self.assertRaises(SystemExit) as cm:
                doctor.main([self.temp_dir.name])
            self.assertEqual(cm.exception.code, 1)
            output = mock_out.getvalue()
            self.assertIn("0 passed", output)
            self.assertIn("1 failures", output)
            self.assertIn("Action required: Resolve critical failures", output)


if __name__ == "__main__":
    unittest.main()
