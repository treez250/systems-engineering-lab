"""Module 17 acceptance checks: a cache that protects the database, and a queue that never loses a job."""

import importlib.util
import os
import random
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tests.support import ROOT

LAB = ROOT / "labs" / "17-cache-queue"


def load(name):
    spec = importlib.util.spec_from_file_location(f"lab17_{name}", LAB / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cache = load("cache")
jobqueue = load("jobqueue")


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class CacheTest(unittest.TestCase):
    def test_hit_miss_and_invalidate(self):
        clock = Clock()
        c = cache.CacheAside(cache.MemoryBackend(clock), ttl_seconds=10, jitter=0)
        calls = []
        loader = lambda: calls.append(1) or {"v": len(calls)}  # noqa: E731
        self.assertEqual(c.get("k", loader), {"v": 1})
        self.assertEqual(c.get("k", loader), {"v": 1}, "a hit does not call the loader")
        self.assertEqual(len(calls), 1)
        c.invalidate("k")
        self.assertEqual(c.get("k", loader), {"v": 2}, "after invalidate, load fresh data")
        clock.now += 11
        self.assertEqual(c.get("k", loader), {"v": 3}, "after the TTL, load again")
        self.assertEqual(c.stats["hits"], 1)

    def test_expiry_has_jitter(self):
        clock = Clock()
        backend = cache.MemoryBackend(clock)
        c = cache.CacheAside(backend, ttl_seconds=100, jitter=0.2, rng=random.Random(1))
        for i in range(200):
            c.get(f"k{i}", lambda: 1)
        expiries = [exp - clock.now for _, exp in backend.data.values()]
        self.assertTrue(all(100 <= e <= 120 for e in expiries))
        self.assertGreater(max(expiries) - min(expiries), 10, "keys loaded together must expire at different times")

    def test_no_stampede(self):
        c = cache.CacheAside(cache.MemoryBackend(), ttl_seconds=60)
        loads = []
        barrier = threading.Barrier(40)

        def slow():
            loads.append(1)
            time.sleep(0.05)
            return "settings"

        results = []

        def request():
            barrier.wait()
            results.append(c.get("hot", slow))

        threads = [threading.Thread(target=request) for _ in range(40)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(loads), 1, "40 simultaneous misses must load from the database once")
        self.assertEqual(results, ["settings"] * 40)


class QueueTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.clock = Clock()
        self.q = jobqueue.JobQueue(Path(self.tmp.name) / "q.db", lock_seconds=30, max_deliveries=3, clock=self.clock)

    def tearDown(self):
        self.tmp.cleanup()

    def test_receive_locks_and_ack_deletes(self):
        first = self.q.enqueue({"n": 1})
        self.q.enqueue({"n": 2})
        m = self.q.receive()
        self.assertEqual((m.id, m.body, m.deliveries), (first, {"n": 1}, 1), "oldest first")
        self.assertEqual(self.q.receive().body, {"n": 2}, "a locked message is hidden from others")
        self.assertIsNone(self.q.receive())
        self.q.ack(m.id)
        self.assertEqual(self.q.counts()["waiting"], 1)

    def test_a_crashed_worker_s_message_comes_back(self):
        self.q.enqueue({"n": 1})
        m = self.q.receive()                  # this worker dies and never acks
        self.clock.now += 31
        again = self.q.receive()
        self.assertEqual((again.id, again.deliveries), (m.id, 2), "at-least-once: the job is handed out again")

    def test_fail_retries_now_and_dead_letters_at_the_limit(self):
        self.q.enqueue({"poison": True})
        for expected in (1, 2, 3):
            m = self.q.receive()
            self.assertEqual(m.deliveries, expected)
            self.q.fail(m.id)
        self.assertIsNone(self.q.receive(), "after max_deliveries it goes to the dead-letter table")
        self.assertEqual(self.q.counts(), {"waiting": 0, "dead": 1})

    def test_two_workers_never_get_the_same_message(self):
        q = jobqueue.JobQueue(Path(self.tmp.name) / "c.db", lock_seconds=60)
        for i in range(200):
            q.enqueue({"n": i})
        got, lock = [], threading.Lock()

        def worker():
            while (m := q.receive()) is not None:
                with lock:
                    got.append(m.id)

        threads = [threading.Thread(target=worker) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(got), 200)
        self.assertEqual(len(set(got)), 200, "each message to exactly one worker while locked")


class EventLogChallengeTest(unittest.TestCase):
    def test_partitions_groups_and_replay(self):
        eventlog = load("eventlog")
        log = eventlog.EventLog(partitions=4)
        for i in range(30):
            log.append(f"call-{i % 3}", {"seq": i})
        p = log.partition_for("call-1")
        seqs = [v["seq"] for _, k, v in log.read(p, 0, 100) if k == "call-1"]
        self.assertEqual(seqs, sorted(seqs), "one key's events stay in order in one partition")
        billing, analytics = eventlog.ConsumerGroup(log, "billing"), eventlog.ConsumerGroup(log, "analytics")
        batch = billing.poll(p, 5)
        billing.commit(p, batch[-1][0])
        self.assertEqual(billing.poll(p, 1)[0][0], batch[-1][0] + 1, "continue after the committed offset")
        self.assertEqual(analytics.poll(p, 1)[0][0], 0, "each group has its own position")
        billing.seek(p, 0)
        self.assertEqual(billing.poll(p, 1)[0][0], 0, "rewind to replay")
        self.assertEqual(sum(len(log.read(q, 0, 1000)) for q in range(4)), 30, "a log keeps every event")


def redis_url():
    try:
        import redis
        url = os.environ.get("LAB_REDIS_URL", "redis://127.0.0.1:6380/0")
        redis.Redis.from_url(url, socket_timeout=2).ping()
        return url
    except Exception:  # noqa: BLE001
        return None


@unittest.skipUnless(redis_url(), "Redis not reachable: ./lab venv and start labs/17-cache-queue/docker-compose.yml")
class RedisTest(unittest.TestCase):
    def test_the_same_cache_on_redis(self):
        backend = cache.RedisBackend(redis_url())
        backend.delete("lab17:test")
        c = cache.CacheAside(backend, ttl_seconds=5)
        loads = []
        self.assertEqual(c.get("lab17:test", lambda: loads.append(1) or [1, 2]), [1, 2])
        self.assertEqual(c.get("lab17:test", lambda: loads.append(1) or [1, 2]), [1, 2])
        self.assertEqual(len(loads), 1)
        backend.delete("lab17:test")


if __name__ == "__main__":
    unittest.main()
