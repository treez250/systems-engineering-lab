"""Module 03 acceptance checks: percentiles you can trust."""

import importlib.util
import random
import sys
import unittest
from pathlib import Path

LAB = Path(__file__).resolve().parents[2] / "labs" / "03-latency"


def load(name):
    spec = importlib.util.spec_from_file_location(f"lab03_{name}", LAB / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses need the module registered
    spec.loader.exec_module(module)
    return module


stats = load("stats")


class PercentileTest(unittest.TestCase):
    def test_nearest_rank_on_one_to_one_hundred(self):
        samples = list(range(1, 101))
        random.Random(3).shuffle(samples)  # input order must not matter
        self.assertEqual([stats.percentile(samples, p) for p in (50, 95, 99, 99.9, 100)], [50, 95, 99, 100, 100])

    def test_every_answer_is_a_measured_value(self):
        samples = [1.5, 9.25, 3.0, 120.0]
        for p in (0, 10, 25, 50, 75, 90, 99, 100):
            self.assertIn(stats.percentile(samples, p), samples)

    def test_edges(self):
        self.assertEqual(stats.percentile([7], 99), 7)
        self.assertEqual(stats.percentile([5, 1, 3], 0), 1, "p0 is the minimum")
        with self.assertRaises(ValueError):
            stats.percentile([], 50)

    def test_the_tail_is_not_hidden_by_the_average(self):
        samples = [10] * 98 + [1000, 1000]
        summary = stats.summarize(samples)
        self.assertLess(summary["mean"], 30)
        self.assertEqual(summary["p99"], 1000, "two slow requests in a hundred must show at p99")

    def test_summary_fields(self):
        summary = stats.summarize(list(range(1, 1001)))
        self.assertEqual(summary["count"], 1000)
        self.assertEqual((summary["min"], summary["p50"], summary["p95"], summary["p99"], summary["p99_9"], summary["max"]),
                         (1, 500, 950, 990, 999, 1000))
        self.assertAlmostEqual(summary["mean"], 500.5)

    def test_histogram_buckets(self):
        self.assertEqual(stats.histogram([1, 10, 11, 100, 101, 5000], [10, 100]), [2, 2, 2])
        self.assertEqual(stats.histogram([], [10, 100]), [0, 0, 0])


class ToolsUseYourStatsTest(unittest.TestCase):
    def test_voice_pipeline_reports_the_tail(self):
        pipeline = load("voice_pipeline")
        totals, per_stage = pipeline.simulate(pipeline.BASELINE, 2000, seed=1)
        self.assertEqual(len(totals), 2000)
        summary = stats.summarize(totals)
        self.assertLess(summary["p50"], summary["p95"])
        stage_p95_sum = sum(stats.percentile(v, 95) for v in per_stage.values())
        self.assertLess(summary["p95"], stage_p95_sum, "slow stages rarely line up in the same turn")


if __name__ == "__main__":
    unittest.main()
