"""Module 02 challenge checks: an analytics module that learns about calls only from events."""

import unittest

from tests.support import OTHER_KEY, LabServer
from tools.archcheck import find_violations, load_rules


class AnalyticsChallengeTest(unittest.TestCase):
    def test_queue_counts_come_from_events(self):
        with LabServer() as lab:
            for destination in ("+18005550100", "+18885550100", "+442071234567", "queue:sales"):
                lab.call("POST", "/v1/call-sessions", {"destination": destination})
            lab.call("POST", "/v1/call-sessions", {"destination": "+18005550199"}, key=OTHER_KEY)
            result = lab.call("GET", "/v1/analytics/queues")
            self.assertEqual(result.status, 200, "add GET /v1/analytics/queues")
            counts = {row["queue"]: row["calls"] for row in result.body["data"]}
            self.assertEqual(counts, {"support": 2, "emea": 1, "direct": 1}, "count only this tenant's calls")

    def test_analytics_is_declared_and_depends_only_on_platform(self):
        rules = load_rules()
        self.assertIn("analytics", rules["modules"], "declare the analytics module in architecture.json")
        self.assertEqual(rules["modules"]["analytics"]["may_import"], ["platform"])
        self.assertEqual([str(v) for v in find_violations() if v.importer == "analytics"], [])


if __name__ == "__main__":
    unittest.main()
