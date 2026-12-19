"""Module 06 challenge checks: polite webhook retries, and a receiver that counts each event once."""

import importlib
import importlib.util
import sqlite3
import statistics
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from callhub.notifications import retry
from tests.support import ROOT

spec = importlib.util.spec_from_file_location("lab06_receiver_logic", ROOT / "labs" / "06-chaos" / "receiver_logic.py")
logic = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = logic
spec.loader.exec_module(logic)


class RetryPolicyTest(unittest.TestCase):
    def test_backoff_grows_with_full_jitter(self):
        for attempts in (1, 3, 6):
            ceiling = min(retry.CAP_SECONDS, retry.BASE_SECONDS * 2 ** (attempts - 1))
            samples = [retry.next_delay_seconds(attempts, 503, None) for _ in range(400)]
            self.assertTrue(all(0 <= s <= ceiling for s in samples), f"attempt {attempts}: stay within 0..{ceiling}")
            self.assertGreater(statistics.pstdev(samples), ceiling * 0.15, "add jitter: delays must not be identical")
            self.assertAlmostEqual(statistics.mean(samples), ceiling / 2, delta=ceiling * 0.15)

    def test_the_cap_holds(self):
        self.assertLessEqual(max(retry.next_delay_seconds(40, 503, None) for _ in range(200)), retry.CAP_SECONDS)

    def test_retry_after_is_honored_within_the_cap(self):
        self.assertEqual(retry.next_delay_seconds(1, 429, "30"), min(30.0, retry.CAP_SECONDS))
        self.assertEqual(retry.next_delay_seconds(1, 503, str(10**9)), retry.CAP_SECONDS)

    def test_giving_up(self):
        self.assertFalse(retry.should_give_up(1, 503))
        self.assertTrue(retry.should_give_up(retry.MAX_ATTEMPTS, 503))
        self.assertTrue(retry.should_give_up(1, 410), "410 Gone means the endpoint is gone: stop now")


class ReceiverDedupeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "receiver.db"
        conn = self.connect()
        logic.setup(conn)
        conn.close()

    def tearDown(self):
        self.tmp.cleanup()

    def connect(self):
        conn = sqlite3.connect(self.path, timeout=10, isolation_level=None, check_same_thread=False)
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def total(self):
        conn = self.connect()
        try:
            return conn.execute("SELECT COALESCE(SUM(completed_calls), 0) FROM monthly_totals").fetchone()[0]
        finally:
            conn.close()

    def test_the_same_event_twice_counts_once(self):
        event = {"id": "evt_1", "type": "call_session.completed"}
        conn = self.connect()
        self.assertTrue(logic.handle_event(conn, event, 1.0))
        self.assertFalse(logic.handle_event(conn, event, 2.0), "the second delivery must be skipped")
        conn.close()
        self.assertEqual(self.total(), 1)

    def test_two_deliveries_at_the_same_moment_count_once(self):
        event = {"id": "evt_race", "type": "call_session.completed"}
        barrier = threading.Barrier(8)

        def deliver():
            conn = self.connect()
            barrier.wait()
            logic.handle_event(conn, event, 1.0)
            conn.close()

        threads = [threading.Thread(target=deliver) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(self.total(), 1)

    def test_different_events_all_count(self):
        conn = self.connect()
        for i in range(5):
            logic.handle_event(conn, {"id": f"evt_{i}", "type": "call_session.completed"}, 1.0)
        conn.close()
        self.assertEqual(self.total(), 5)


if __name__ == "__main__":
    unittest.main()
