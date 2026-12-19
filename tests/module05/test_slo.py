"""Module 05 acceptance checks: SLIs, error budgets and multiwindow burn-rate alerts."""

import importlib.util
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

LAB = Path(__file__).resolve().parents[2] / "labs" / "05-slo"
spec = importlib.util.spec_from_file_location("lab05_slo", LAB / "slo.py")
slo = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = slo
spec.loader.exec_module(slo)

NOW = datetime(2026, 1, 5, 12, 0, tzinfo=timezone.utc).timestamp()


def iso(t):
    dt = datetime.fromtimestamp(t, tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def event(status=201, latency_ms=5.0, route="POST /v1/call-sessions", t=NOW):
    return {"ts": iso(t), "route": route, "status": status, "latency_ms": latency_ms}


def traffic(seconds_ago_start, seconds_ago_end, per_minute, bad_share):
    """Steady traffic between two moments, with a fixed share of 500s."""
    out = []
    t = NOW - seconds_ago_start
    i = 0
    while t <= NOW - seconds_ago_end:
        for _ in range(per_minute):
            i += 1
            bad = (i % round(1 / bad_share) == 0) if bad_share else False
            out.append(event(503 if bad else 200, t=t))
        t += 60
    return out


class SliTest(unittest.TestCase):
    def test_availability_counts_only_api_traffic_and_server_errors(self):
        events = [event(201), event(400), event(404), event(500), event(503),
                  event(200, route="GET /healthz"), event(500, route="GET /metrics")]
        self.assertEqual(slo.availability(events), (3, 5), "4xx are good; 5xx are bad; non-API routes do not count")

    def test_latency_sli(self):
        events = [event(latency_ms=x) for x in (1, 100, 250, 251, 900)] + [event(latency_ms=5000, route="GET /healthz")]
        self.assertEqual(slo.latency(events, 250), (3, 5), "250 ms exactly is within a 250 ms target")

    def test_error_budget_example_from_the_docstring(self):
        budget = slo.error_budget(0.995, 9960, 10000)
        self.assertAlmostEqual(budget["allowed_bad"], 50.0)
        self.assertEqual(budget["bad"], 40)
        self.assertAlmostEqual(budget["consumed"], 0.8)
        self.assertAlmostEqual(budget["remaining"], 0.2)

    def test_overspent_and_empty_budgets(self):
        self.assertAlmostEqual(slo.error_budget(0.99, 9700, 10000)["consumed"], 3.0)
        self.assertLess(slo.error_budget(0.99, 9700, 10000)["remaining"], 0)
        self.assertEqual(slo.error_budget(0.99, 0, 0)["consumed"], 0.0)

    def test_burn_rate(self):
        self.assertAlmostEqual(slo.burn_rate(0.995, 990, 1000), 2.0, msg="1% bad against a 0.5% budget is 2x")
        self.assertAlmostEqual(slo.burn_rate(0.999, 1000, 1000), 0.0)
        self.assertEqual(slo.burn_rate(0.999, 0, 0), 0.0)


class AlertTest(unittest.TestCase):
    SLO = 0.999

    def test_quiet_when_healthy(self):
        events = traffic(4 * 86400, 0, 2, 0.0005)  # 0.05% bad: half the budget
        self.assertEqual(slo.firing_alerts(events, NOW, self.SLO), [])

    def test_fast_burn_pages(self):
        events = traffic(4 * 86400, 0, 2, 0) + traffic(3000, 0, 60, 0.05)  # 5% bad for the last 50 minutes: 50x
        self.assertIn("page: fast burn", slo.firing_alerts(events, NOW, self.SLO))

    def test_a_spike_that_already_ended_does_not_page(self):
        # 5% bad from 60 to 20 minutes ago, healthy since. The long window still looks bad;
        # the 5-minute window shows it is over. Paging someone now would wake them for nothing.
        events = traffic(4 * 86400, 0, 2, 0) + traffic(3600, 1200, 60, 0.05) + traffic(1199, 0, 60, 0)
        self.assertNotIn("page: fast burn", slo.firing_alerts(events, NOW, self.SLO))

    def test_a_short_blip_does_not_page(self):
        # Ten errors in the last minute of a healthy hour: 32x over 5 minutes, but under 3x over the hour.
        events = traffic(2 * 3600, 0, 60, 0) + [event(500, t=NOW - s) for s in range(0, 60, 6)]
        self.assertNotIn("page: fast burn", slo.firing_alerts(events, NOW, self.SLO))

    def test_steady_slow_leak_opens_a_ticket_not_a_page(self):
        events = traffic(3 * 86400, 0, 2, 0.002)  # 0.2% bad for 3 days: 2x
        self.assertEqual(slo.firing_alerts(events, NOW, self.SLO), ["ticket: steady burn"])

    def test_time_scale_compresses_windows(self):
        # With time_scale 1/60, "1 hour" means 60 seconds and "5 minutes" means 5 seconds.
        events = [event(200, t=NOW - s) for s in range(0, 120)] + [event(500, t=NOW - s) for s in range(0, 60, 2)]
        self.assertIn("page: fast burn", slo.firing_alerts(events, NOW, self.SLO, time_scale=1 / 60))


class DeliveryChallengeTest(unittest.TestCase):
    def test_on_time_late_and_pending(self):
        rows = [
            {"created_at": NOW - 300, "delivered_at": NOW - 290},   # on time
            {"created_at": NOW - 300, "delivered_at": NOW - 200},   # late
            {"created_at": NOW - 300, "delivered_at": None},        # late: never arrived
            {"created_at": NOW - 10, "delivered_at": None},         # still has time: not counted
        ]
        self.assertEqual(slo.delivery_sli(rows, 60, NOW), (1, 3))


if __name__ == "__main__":
    unittest.main()
