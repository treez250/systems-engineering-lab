"""Module 07 acceptance checks: a routing config is validated before it can hurt anyone."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from callhub.routing.rules import RoutingTable
from callhub.routing.validate import problems
from tests.support import ROOT

CONFIGS = ROOT / "labs" / "07-incident" / "configs"
GOOD = json.loads((CONFIGS / "v3-current.json").read_text())
BAD = json.loads((CONFIGS / "v4-partner-sip.json").read_text())
FIXED = json.loads((CONFIGS / "v5-partner-sip-fixed.json").read_text())
SLOW_INPUT = "sip:afterhoursnurselinepager7@pbx.example"


class ValidateTest(unittest.TestCase):
    def test_good_configs_pass(self):
        self.assertEqual(problems(GOOD), [])
        self.assertEqual(problems(FIXED), [])

    def test_the_incident_config_is_rejected_by_name_and_quickly(self):
        started = time.time()
        found = problems(BAD)
        self.assertLess(time.time() - started, 5, "validation itself must have a time limit")
        self.assertTrue(any("partner-sip" in p for p in found), f"name the slow rule; got {found}")

    def test_shape_problems(self):
        cases = {
            "pattern does not compile": {"version": 6, "rules": [{"name": "x", "pattern": "(", "queue": "a"}]},
            "duplicate names": {"version": 6, "rules": [{"name": "x", "pattern": "a", "queue": "a"},
                                                         {"name": "x", "pattern": "b", "queue": "b"}]},
            "bad queue": {"version": 6, "rules": [{"name": "x", "pattern": "a", "queue": "Not A Queue!"}]},
            "missing field": {"version": 6, "rules": [{"name": "x", "queue": "a"}]},
            "bad version": {"version": "six", "rules": []},
        }
        for label, config in cases.items():
            with self.subTest(label):
                self.assertNotEqual(problems(config), [], f"expected a problem for: {label}")


class LiveReloadTest(unittest.TestCase):
    def test_a_bad_file_never_replaces_the_live_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "routing.json"
            path.write_text(json.dumps(GOOD))
            table = RoutingTable(path, check_seconds=0)
            path.write_text(json.dumps(BAD))
            later = time.time() + 5
            os.utime(path, (later, later))
            table.route("+15551234567")  # notices the change
            started = time.perf_counter()
            table.route(SLOW_INPUT)
            self.assertLess(time.perf_counter() - started, 0.05, "the slow rule must not be serving traffic")
            self.assertEqual(table.active.version, 3)
            self.assertIsNotNone(table.last_error)


class DeployTest(unittest.TestCase):
    def test_deploy_refuses_a_bad_config_and_leaves_the_live_file_alone(self):
        live = ROOT / "config" / "routing.json"
        before = live.read_text()
        result = subprocess.run([sys.executable, str(ROOT / "labs" / "07-incident" / "deploy.py"), str(CONFIGS / "v4-partner-sip.json")],
                                capture_output=True, text=True, timeout=30)
        try:
            self.assertNotEqual(result.returncode, 0, "deploy must fail for the incident config")
            self.assertEqual(live.read_text(), before)
        finally:
            if live.read_text() != before:  # put things back if the check failed
                live.write_text(before)


if __name__ == "__main__":
    unittest.main()
