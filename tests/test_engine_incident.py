import json
import os
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import engine_incident

TASK_ID_RE = re.compile(r"^- \[ \] \*\*(TASK-ENG-[0-9A-Z]+):", re.M)


class TestEngineIncidentScoutIds(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.incident_file = os.path.join(self.temp_dir.name, "engine_issues.jsonl")
        self.patcher = patch.object(
            engine_incident, "get_global_incidents_path", return_value=self.incident_file
        )
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.temp_dir.cleanup()

    def _add_incident(self, script, signature, message="boom", status="pending"):
        entry = {
            "timestamp": "2026-12-17T12:00:00-03:00",
            "script": script,
            "signature": signature.upper(),
            "message": message,
            "project_dir": "/home/joao/dev/proj",
            "stack_trace": "",
            "status": status,
        }
        with open(self.incident_file, "a") as f:
            f.write(json.dumps(entry) + "\n")

    def _ids(self, text):
        return TASK_ID_RE.findall(text)

    def test_no_pending_incidents_returns_empty(self):
        self.assertEqual(engine_incident.format_scout_tasks(), "")

    def test_repeated_formatting_same_incident_yields_same_id(self):
        self._add_incident("scripts/dispatch-worker.sh", "FLEET_EXHAUSTED")
        first = engine_incident.format_scout_tasks()
        second = engine_incident.format_scout_tasks()
        ids = self._ids(first)
        self.assertEqual(len(ids), 1)
        self.assertRegex(ids[0], r"^TASK-ENG-[0-9A-Z]{8,}$")
        self.assertNotEqual(ids[0], "TASK-ENG-01")
        self.assertEqual(ids, self._ids(second))
        self.assertEqual(first, second)

    def test_distinct_signatures_never_share_id(self):
        self._add_incident("scripts/dispatch-worker.sh", "FLEET_EXHAUSTED")
        self._add_incident("scripts/dispatch-worker.sh", "SOCKET_STALL")
        ids = self._ids(engine_incident.format_scout_tasks(limit=5))
        self.assertEqual(len(ids), 2)
        self.assertEqual(len(set(ids)), 2)

    def test_same_signature_different_script_never_share_id(self):
        self._add_incident("scripts/dispatch-worker.sh", "FLEET_EXHAUSTED")
        self._add_incident("scripts/settle-task.sh", "FLEET_EXHAUSTED")
        ids = self._ids(engine_incident.format_scout_tasks(limit=5))
        self.assertEqual(len(ids), 2)
        self.assertEqual(len(set(ids)), 2)

    def test_new_incident_does_not_renumber_existing_task_id(self):
        self._add_incident("scripts/dispatch-worker.sh", "FLEET_EXHAUSTED")
        original_id = self._ids(engine_incident.format_scout_tasks())[0]

        # A second, distinct pending incident appears; the first must keep its id.
        self._add_incident("scripts/engine_incident.py", "QUOTA_EXHAUSTED")
        output = engine_incident.format_scout_tasks(limit=5)
        self.assertIn(original_id, self._ids(output))

    def test_id_independent_of_registry_line_order(self):
        self._add_incident("scripts/a.py", "SIG_ONE")
        self._add_incident("scripts/b.py", "SIG_TWO")

        def sig_to_id():
            mapping = {}
            for block in engine_incident.format_scout_tasks(limit=5).split("\n\n"):
                task_id = self._ids(block)[0]
                sig = re.search(r"Resolve (SIG_[A-Z_]+) in", block).group(1)
                mapping[sig] = task_id
            return mapping

        forward = sig_to_id()
        self.assertEqual(len(forward), 2)

        # Rewrite registry with reversed line order; ids must not change.
        with open(self.incident_file) as f:
            lines = f.readlines()
        with open(self.incident_file, "w") as f:
            f.writelines(reversed(lines))
        self.assertEqual(forward, sig_to_id())

    def test_resolved_incident_excluded(self):
        self._add_incident("scripts/dispatch-worker.sh", "FLEET_EXHAUSTED", status="resolved")
        self.assertEqual(engine_incident.format_scout_tasks(), "")

    def test_stable_task_id_is_pure_function_of_key(self):
        id_a = engine_incident._stable_task_id("FLEET_EXHAUSTED", "scripts/dispatch-worker.sh")
        id_b = engine_incident._stable_task_id("FLEET_EXHAUSTED", "scripts/dispatch-worker.sh")
        id_c = engine_incident._stable_task_id("SOCKET_STALL", "scripts/dispatch-worker.sh")
        self.assertEqual(id_a, id_b)
        self.assertNotEqual(id_a, id_c)
        self.assertRegex(id_a, r"^TASK-ENG-[0-9A-F]{8}$")


if __name__ == "__main__":
    unittest.main()
