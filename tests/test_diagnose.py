import os
import sys
import unittest
import tempfile
import importlib.util

SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
script_path = os.path.join(SCRIPTS_DIR, "diagnose-failure.py")
spec = importlib.util.spec_from_file_location("diagnose_failure", script_path)
diagnose = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diagnose)


class TestDiagnose(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp_dir.cleanup()

    def _create_log(self, text):
        p = os.path.join(self.temp_dir.name, "worker.log")
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def test_diagnose_quota_exhausted(self):
        log = self._create_log("Error 429: Free usage limit reached for this model. Try again later.")
        sig, reason, _ = diagnose.diagnose_log(log)
        self.assertEqual(sig, "QUOTA_EXHAUSTED")

        log2 = self._create_log("rate_limit_exceeded: TPM limit reached on free tier.")
        sig2, _, _ = diagnose.diagnose_log(log2)
        self.assertEqual(sig2, "QUOTA_EXHAUSTED")

    def test_diagnose_compiler_error(self):
        log = self._create_log("src/core/ats/jobContext.ts:45:11 - error TS2366: Function lacks ending return statement.")
        sig, _, _ = diagnose.diagnose_log(log)
        self.assertEqual(sig, "COMPILER_ERROR")

        log2 = self._create_log("FAILED tests/options.test.ts > Options page > should save profile correctly")
        sig2, _, _ = diagnose.diagnose_log(log2)
        self.assertEqual(sig2, "COMPILER_ERROR")

        log3 = self._create_log("svelte-check found 2 errors and 0 warnings")
        sig3, _, _ = diagnose.diagnose_log(log3)
        self.assertEqual(sig3, "COMPILER_ERROR")

    def test_diagnose_socket_stall(self):
        log = self._create_log("Model stall detected (no output or progress for 90s). Forcing failover...")
        sig, _, _ = diagnose.diagnose_log(log)
        self.assertEqual(sig, "SOCKET_STALL")

    def test_diagnose_context_bloat(self):
        lines = ["reading path /home/src/file{}.ts".format(i) for i in range(12)]
        log = self._create_log("\n".join(lines))
        sig, _, metrics = diagnose.diagnose_log(log)
        self.assertEqual(sig, "CONTEXT_BLOAT")
        self.assertGreaterEqual(metrics["files_read"], 10)

    def test_diagnose_model_abort(self):
        log = self._create_log("I have inspected the codebase and determined no changes are required.")
        sig, _, _ = diagnose.diagnose_log(log)
        self.assertEqual(sig, "MODEL_ABORT")

    def test_record_retrospective_empty_diff(self):
        retro_file = os.path.join(self.temp_dir.name, "retrospectives.jsonl")
        orig_get_path = diagnose.get_global_retro_path
        diagnose.get_global_retro_path = lambda: retro_file
        try:
            diagnose.record_retrospective(self.temp_dir.name, "TASK-INV-01", "builder-model", "EMPTY_DIFF", "No functional changes.")
            self.assertTrue(os.path.exists(retro_file))
            with open(retro_file) as f:
                content = f.read()
            self.assertIn("TASK-INV-01", content)
            self.assertIn("EMPTY_DIFF", content)
        finally:
            diagnose.get_global_retro_path = orig_get_path

    def test_skip_model_abort_flag_skips_retrospective(self):
        log = self._create_log("I have inspected the codebase and determined no changes are required.")
        retro_file = os.path.join(self.temp_dir.name, "retrospectives.jsonl")
        orig_get_path = diagnose.get_global_retro_path
        orig_argv = sys.argv
        diagnose.get_global_retro_path = lambda: retro_file
        sys.argv = ["diagnose-failure.py", self.temp_dir.name, "TASK-15", "test-model", log, "5", "--skip-model-abort"]
        try:
            with self.assertRaises(SystemExit) as cm:
                diagnose.main()
            self.assertEqual(cm.exception.code, 0)
            self.assertFalse(os.path.exists(retro_file))
        finally:
            diagnose.get_global_retro_path = orig_get_path
            sys.argv = orig_argv

    def test_skip_model_abort_flag_still_logs_other_failures(self):
        log = self._create_log("Error 429: Free usage limit reached for this model. Try again later.")
        retro_file = os.path.join(self.temp_dir.name, "retrospectives.jsonl")
        orig_get_path = diagnose.get_global_retro_path
        orig_argv = sys.argv
        diagnose.get_global_retro_path = lambda: retro_file
        sys.argv = ["diagnose-failure.py", self.temp_dir.name, "TASK-15", "test-model", log, "5", "--skip-model-abort"]
        try:
            diagnose.main()
            self.assertTrue(os.path.exists(retro_file))
            with open(retro_file, encoding="utf-8") as f:
                content = f.read()
            self.assertIn("QUOTA_EXHAUSTED", content)
            self.assertIn("TASK-15", content)
        finally:
            diagnose.get_global_retro_path = orig_get_path
            sys.argv = orig_argv

    def test_dispatch_worker_passes_skip_model_abort(self):
        dispatch_path = os.path.join(SCRIPTS_DIR, "dispatch-worker.sh")
        with open(dispatch_path, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("--skip-model-abort", content)

    def test_diagnose_compiler_error_includes_concrete_line(self):
        log = self._create_log("ok\nsrc/app.ts:12:5 - error TS2322: Type 'string' is not assignable to type 'number'.\n")
        sig, reason, _ = diagnose.diagnose_log(log)
        self.assertEqual(sig, "COMPILER_ERROR")
        self.assertIn("TS2322", reason)

    def test_main_status_override_accepts_custom_reason(self):
        retro_file = os.path.join(self.temp_dir.name, "retrospectives.jsonl")
        orig_get_path = diagnose.get_global_retro_path
        orig_argv = sys.argv
        diagnose.get_global_retro_path = lambda: retro_file
        sys.argv = [
            "diagnose-failure.py",
            self.temp_dir.name,
            "TASK-133",
            "test-model",
            "",
            "1",
            "FORBIDDEN_FILE",
            "Forbidden file changed: .amase/scope.md",
        ]
        try:
            with self.assertRaises(SystemExit) as cm:
                diagnose.main()
            self.assertEqual(cm.exception.code, 0)
            with open(retro_file, encoding="utf-8") as f:
                content = f.read()
            self.assertIn("FORBIDDEN_FILE", content)
            self.assertIn("Forbidden file changed: .amase/scope.md", content)
        finally:
            diagnose.get_global_retro_path = orig_get_path
            sys.argv = orig_argv


if __name__ == "__main__":
    unittest.main()
