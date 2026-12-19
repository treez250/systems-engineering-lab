"""Module 06 acceptance checks: backoff with jitter, bounded retries, a circuit breaker,
and a dialer that survives a hanging carrier and lost answers."""

import sys
import time
import unittest

from callhub.platform.resilience import CircuitBreaker, CircuitOpenError, backoff_delay, retry
from tests.support import ROOT, LabServer

sys.path.insert(0, str(ROOT / "labs" / "common"))
import fake_provider  # noqa: E402


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class BackoffTest(unittest.TestCase):
    def test_full_jitter_bounds(self):
        self.assertEqual(backoff_delay(1, 0.2, 2.0, rand=lambda: 1.0), 0.2)
        self.assertEqual(backoff_delay(3, 0.2, 2.0, rand=lambda: 1.0), 0.8)
        self.assertEqual(backoff_delay(10, 0.2, 2.0, rand=lambda: 1.0), 2.0, "the cap holds")
        self.assertEqual(backoff_delay(5, 0.2, 2.0, rand=lambda: 0.0), 0.0, "full jitter can retry at once")
        self.assertAlmostEqual(backoff_delay(4, 0.2, 2.0, rand=lambda: 0.5), 0.8)


class RetryTest(unittest.TestCase):
    def test_retries_then_succeeds(self):
        calls, sleeps = [], []

        def flaky():
            calls.append(1)
            if len(calls) < 3:
                raise ConnectionError("nope")
            return "ok"

        self.assertEqual(retry(flaky, attempts=3, sleep=sleeps.append, rand=lambda: 1.0), "ok")
        self.assertEqual(len(calls), 3)
        self.assertEqual(sleeps, [0.2, 0.4], "wait between tries, growing each time")

    def test_gives_up_and_raises_the_last_error(self):
        sleeps = []
        with self.assertRaises(TimeoutError):
            retry(lambda: (_ for _ in ()).throw(TimeoutError("slow")), attempts=4, sleep=sleeps.append, rand=lambda: 1.0)
        self.assertEqual(len(sleeps), 3, "no sleep after the final attempt")

    def test_does_not_retry_what_cannot_succeed(self):
        calls = []

        def bad_request():
            calls.append(1)
            raise ValueError("400: your input is wrong")

        with self.assertRaises(ValueError):
            retry(bad_request, attempts=5, retryable=lambda e: not isinstance(e, ValueError), sleep=lambda s: None)
        self.assertEqual(len(calls), 1)


class BreakerTest(unittest.TestCase):
    def test_opens_fails_fast_then_tests_with_one_call(self):
        clock = FakeClock()
        breaker = CircuitBreaker(failure_threshold=3, reset_seconds=10, clock=clock)
        calls = []

        def down():
            calls.append(1)
            raise ConnectionError("down")

        for _ in range(3):
            with self.assertRaises(ConnectionError):
                breaker.call(down)
        self.assertEqual(breaker.state, "open")
        with self.assertRaises(CircuitOpenError):
            breaker.call(down)
        self.assertEqual(len(calls), 3, "an open breaker does not call the dependency")

        clock.now += 10
        self.assertEqual(breaker.call(lambda: "back"), "back", "after reset_seconds one trial call goes through")
        self.assertEqual(breaker.state, "closed")

    def test_a_failed_trial_opens_it_again(self):
        clock = FakeClock()
        breaker = CircuitBreaker(failure_threshold=1, reset_seconds=5, clock=clock)
        with self.assertRaises(ConnectionError):
            breaker.call(lambda: (_ for _ in ()).throw(ConnectionError()))
        clock.now += 5
        with self.assertRaises(ConnectionError):
            breaker.call(lambda: (_ for _ in ()).throw(ConnectionError()))
        self.assertEqual(breaker.state, "open")
        with self.assertRaises(CircuitOpenError):
            breaker.call(lambda: "x")

    def test_success_resets_the_count(self):
        breaker = CircuitBreaker(failure_threshold=2, reset_seconds=5, clock=FakeClock())

        def fail():
            raise ConnectionError()

        with self.assertRaises(ConnectionError):
            breaker.call(fail)
        breaker.call(lambda: "ok")
        with self.assertRaises(ConnectionError):
            breaker.call(fail)
        self.assertEqual(breaker.state, "closed", "a success in between resets the count")
        with self.assertRaises(ConnectionError):
            breaker.call(fail)
        self.assertEqual(breaker.state, "open", "two failures in a row open it")


class DialerTest(unittest.TestCase):
    def setUp(self):
        self.server, self.carrier = fake_provider.start()
        url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.lab = LabServer(workers=True, provider_url=url).__enter__()

    def tearDown(self):
        fake_provider.stop(self.server, self.carrier)  # frees a dialer stuck on a hanging request first
        self.lab.__exit__(None, None, None)

    def ringing(self):
        return self.lab.query("SELECT COUNT(*) FROM call_sessions WHERE status = 'ringing'")[0][0]

    def wait(self, want, timeout):
        deadline = time.time() + timeout
        while time.time() < deadline and self.ringing() < want:
            time.sleep(0.2)
        return self.ringing()

    def test_dialer_recovers_after_the_carrier_stops_hanging(self):
        self.carrier.set_faults({"mode": "hang"})
        for _ in range(2):
            self.lab.call("POST", "/v1/call-sessions", {"destination": "+15551234567"})
        time.sleep(1)
        self.carrier.set_faults({"mode": "normal"})
        for _ in range(2):
            self.lab.call("POST", "/v1/call-sessions", {"destination": "+15551234567"})
        self.assertEqual(self.wait(4, 15), 4, "add a timeout to every carrier call (calls/provider.py)")

    def test_a_lost_answer_does_not_place_a_second_call(self):
        self.carrier.set_faults({"drop_first": True})
        for _ in range(3):
            self.lab.call("POST", "/v1/call-sessions", {"destination": "+15551234567"})
        self.assertEqual(self.wait(3, 15), 3)
        self.assertEqual(self.carrier.stats()["extra_calls_placed"], 0,
                         "send an Idempotency-Key to the carrier so a retry cannot ring the customer twice")


if __name__ == "__main__":
    unittest.main()
