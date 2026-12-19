"""Module 11 acceptance checks: the cost model's arithmetic, worked by hand for the example assumptions."""

import importlib.util
import sys
import unittest

from tests.support import ROOT

spec = importlib.util.spec_from_file_location("lab11_model", ROOT / "labs" / "11-cost" / "model.py")
model = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = model
spec.loader.exec_module(model)

A = model.load(ROOT / "labs" / "11-cost" / "assumptions.example.json")


class ModelTest(unittest.TestCase):
    def test_servers_needed(self):
        self.assertEqual(model.servers_needed(300, 1, 0.3, 2, 0.2), 10, "4 per site, 2 sites, plus 2 spares")
        self.assertEqual(model.servers_needed(300, 1, 0.3, 1, 0), 4)
        self.assertEqual(model.servers_needed(100, 1, 0.0, 1, 0), 1, "exactly 1.0 servers is 1, not 2")

    def test_cloud(self):
        self.assertEqual(model.cloud_monthly(A), {"compute": 3000, "database": 3750, "storage": 100,
                                                  "egress": 900, "labor": 7500, "total": 15250})

    def test_dedicated(self):
        self.assertEqual(model.dedicated_monthly(A), {"servers": 8, "rent": 3200, "bandwidth": 0, "storage": 40,
                                                      "labor": 15000, "migration": 2500, "total": 20740})

    def test_owned(self):
        self.assertEqual(model.owned_monthly(A), {"servers": 10, "hardware": 1500, "colo": 1500, "bandwidth": 20,
                                                  "storage": 20, "labor": 22500, "migration": 2500, "total": 28040})

    def test_one_site_drops_the_premium_and_halves_the_servers(self):
        single = model.with_value(A, "availability.sites", 1)
        self.assertEqual(model.cloud_monthly(single)["total"], 2400 + 3000 + 100 + 900 + 7500)
        self.assertEqual(model.owned_monthly(single)["servers"], 5)

    def test_the_recommendation_changes_with_the_assumptions(self):
        self.assertEqual(model.recommend(A)[0], "cloud", "at this size, people cost more than machines")
        self.assertEqual(model.recommend(model.with_value(A, "workload.peak_rps", 30000))[0], "owned")
        self.assertEqual(model.recommend(model.with_value(A, "staffing.owned_ops_fte", 0.5))[0], "owned")
        self.assertEqual(set(model.recommend(A)[1]), {"cloud", "dedicated", "owned"})


class BreakevenChallengeTest(unittest.TestCase):
    def test_where_owning_starts_to_pay(self):
        value = model.breakeven(A, "workload.peak_rps", 300, 30000, "owned", "cloud")
        self.assertIsNotNone(value)
        self.assertTrue(19000 <= value <= 22000, f"got {value}: whole servers make the crossover a band near 20,000")

    def test_no_flip_returns_none(self):
        self.assertIsNone(model.breakeven(A, "workload.peak_rps", 300, 30000, "dedicated", "cloud"))


if __name__ == "__main__":
    unittest.main()
