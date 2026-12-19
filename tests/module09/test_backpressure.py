"""Module 09 acceptance checks: a bounded queue, honest 429s, and a wait that stays bounded under overload."""

import http.client
import importlib.util
import json
import queue
import sys
import threading
import time
import unittest

from tests.support import ROOT

LAB = ROOT / "labs" / "09-capacity"
sys.path.insert(0, str(LAB))
admission = importlib.import_module("admission")
fanout = importlib.import_module("fanout")


class BoundedQueueTest(unittest.TestCase):
    def test_rejects_when_full_and_counts_it(self):
        q = admission.BoundedQueue(3)
        self.assertEqual([q.offer(i) for i in range(5)], [True, True, True, False, False])
        self.assertEqual((q.depth(), q.rejected), (3, 2))

    def test_offer_many_is_all_or_nothing(self):
        q = admission.BoundedQueue(10)
        self.assertTrue(q.offer_many(list(range(8))))
        self.assertFalse(q.offer_many(list(range(5))), "5 more do not fit, so none go in")
        self.assertEqual(q.depth(), 8)

    def test_first_in_first_out_and_timeout(self):
        q = admission.BoundedQueue(5)
        for i in range(3):
            q.offer(i)
        self.assertEqual([q.take(timeout=0.1) for _ in range(3)], [0, 1, 2])
        started = time.time()
        with self.assertRaises(queue.Empty):
            q.take(timeout=0.2)
        self.assertGreaterEqual(time.time() - started, 0.15)

    def test_never_exceeds_the_limit_under_concurrency(self):
        q = admission.BoundedQueue(500)
        threads = [threading.Thread(target=lambda: [q.offer(i) for i in range(1000)]) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(q.depth(), 500)
        self.assertEqual(q.rejected, 8 * 1000 - 500)

    def test_retry_after_comes_from_the_drain_rate(self):
        q = admission.BoundedQueue(1000)
        q.offer_many(list(range(900)))
        self.assertEqual(q.retry_after_seconds(300), 3, "900 waiting at 300 a second: about 3 seconds")
        self.assertEqual(q.retry_after_seconds(0), 1)
        self.assertEqual(admission.BoundedQueue(10).retry_after_seconds(500), 1, "never less than 1 second")


class ServiceUnderOverloadTest(unittest.TestCase):
    def test_overload_gets_429s_and_the_wait_stays_bounded(self):
        server, service = fanout.start(workers=4, fanout=20, sink_ms=5, max_depth=400)
        port = server.server_address[1]
        statuses, retry_after = [], []

        def blast():
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            end = time.time() + 3
            while time.time() < end:  # far more than 4 workers can deliver
                conn.request("POST", "/publish", body=b'{"topic":"t"}', headers={"Content-Type": "application/json"})
                response = conn.getresponse()
                response.read()
                statuses.append(response.status)
                if response.status == 429:
                    retry_after.append(response.getheader("Retry-After"))
                time.sleep(0.005)
            conn.close()

        threads = [threading.Thread(target=blast) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        time.sleep(1.5)
        stats = service.stats()
        service.stop()
        server.shutdown()
        server.server_close()
        self.assertIn(429, statuses, "when the queue is full, say so with 429")
        self.assertTrue(all(v and v.isdigit() and int(v) >= 1 for v in retry_after), "send Retry-After in seconds")
        self.assertLessEqual(stats["max_depth_seen"], 400, "the queue must never grow past its limit")
        self.assertLess(stats["latency_p99_ms"], 1500, "a bounded queue bounds the wait")


class FairQueueChallengeTest(unittest.TestCase):
    def test_a_flood_from_one_tenant_does_not_starve_another(self):
        q = admission.FairQueue(max_depth_per_tenant=1000)
        for i in range(1000):
            q.offer("noisy", i)
        self.assertFalse(q.offer("noisy", "one too many"), "each tenant has its own limit")
        for i in range(10):
            self.assertTrue(q.offer("quiet", i), "a full lane does not block other tenants")
        served = [q.take(timeout=0.1)[0] for _ in range(20)]
        self.assertEqual(served.count("quiet"), 10, "quiet's 10 items are served within the next 20, interleaved")
        self.assertEqual(q.depth("quiet"), 0)
        self.assertEqual(q.depth(), 990)


if __name__ == "__main__":
    unittest.main()
