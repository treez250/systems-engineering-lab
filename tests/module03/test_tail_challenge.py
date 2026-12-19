"""Module 03 challenge checks: fan-out makes the tail common; hedging cuts it."""

import random
import unittest

from tests.module03.test_stats import load, stats

tail = load("tail")


def backend(rng):
    # 99% of answers take about 10 ms; 1% take about 1000 ms.
    return 1000.0 if rng.random() < 0.01 else 10.0


class TailChallengeTest(unittest.TestCase):
    def test_probability_of_a_slow_request(self):
        self.assertAlmostEqual(tail.p_any_slow(0.01, 1), 0.01)
        self.assertAlmostEqual(tail.p_any_slow(0.01, 100), 0.634, places=3)
        self.assertEqual(tail.p_any_slow(0.0, 1000), 0.0)

    def test_simulation_matches_the_math(self):
        totals = tail.simulate_fanout(100, 4000, backend, random.Random(11))
        slow_share = sum(1 for t in totals if t >= 1000) / len(totals)
        self.assertAlmostEqual(slow_share, tail.p_any_slow(0.01, 100), delta=0.03)

    def test_hedging_cuts_the_tail(self):
        plain = tail.simulate_fanout(100, 3000, backend, random.Random(5))
        hedged = tail.simulate_fanout(100, 3000, backend, random.Random(5), hedge_after_ms=50)
        self.assertGreaterEqual(stats.percentile(plain, 99), 1000)
        self.assertLessEqual(stats.percentile(hedged, 99), 70, "a second copy after 50 ms almost always wins")


if __name__ == "__main__":
    unittest.main()
