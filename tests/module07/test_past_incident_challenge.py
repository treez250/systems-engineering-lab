"""Module 07 challenge checks: reconstruct a past incident from its evidence.

These tests work the answers out from data/ themselves, then compare with yours.
"""

import csv
import json
import unittest
from collections import Counter
from datetime import datetime
from pathlib import Path

from tests.support import ROOT

HERE = ROOT / "labs" / "07-incident" / "past-incident"


def t(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")


def truth():
    calls = list(csv.DictReader(open(HERE / "data" / "calls.csv")))
    delayed = [c for c in calls if (t(c["rang_at"]) - t(c["created_at"])).total_seconds() > 60]
    metrics = [json.loads(line) for line in open(HERE / "data" / "metrics.jsonl")]
    frozen = next(m["dialer_last_tick"] for prev, m in zip(metrics, metrics[1:])
                  if m["dialer_last_tick"] == prev["dialer_last_tick"])
    first_ticket = open(HERE / "data" / "tickets.log").readline().split()[0]
    return {
        "impact_start": frozen[11:19],
        "impact_end": max(c["rang_at"] for c in delayed)[11:19],
        "detected_at": first_ticket[11:19],
        "minutes_to_detect": round((t(first_ticket) - t(frozen)).total_seconds() / 60, 1),
        "calls_delayed_over_60s": len(delayed),
        "worst_affected_tenant": Counter(c["tenant"] for c in delayed).most_common(1)[0][0],
        "did_the_1355_deploy_cause_it": False,
    }


class PastIncidentTest(unittest.TestCase):
    def test_answers(self):
        answers = json.loads((HERE / "answers.json").read_text())
        expected = truth()
        for field, value in expected.items():
            with self.subTest(field):
                given = answers.get(field)
                if isinstance(value, float):
                    self.assertIsNotNone(given, f"fill in {field}")
                    self.assertAlmostEqual(float(given), value, delta=0.2, msg=field)
                else:
                    self.assertEqual(given, value, f"{field}: check the evidence again")


if __name__ == "__main__":
    unittest.main()
