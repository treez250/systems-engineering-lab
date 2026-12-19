#!/usr/bin/env python3
"""Two experiments: a cache stampede, and workers that crash while handling jobs.

Usage:  python3 labs/17-cache-queue/experiments.py
        python3 labs/17-cache-queue/experiments.py --redis redis://127.0.0.1:6380/0   # cache on real Redis
"""

from __future__ import annotations

import argparse
import random
import sqlite3
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache as cache_mod  # noqa: E402
import jobqueue  # noqa: E402

DB_MS = 20  # one "database" query for tenant settings


def slow_settings(tenant: str, counter: list) -> dict:
    counter[0] += 1
    time.sleep(DB_MS / 1000)
    return {"tenant": tenant, "features": ["recording", "translation"], "hours": "09:00-17:00"}


def stampede(backend) -> None:
    c = cache_mod.CacheAside(backend, ttl_seconds=60)
    loads = [0]
    barrier = threading.Barrier(50)
    times = []

    def request() -> None:
        barrier.wait()
        t0 = time.perf_counter()
        c.get("settings:tenant-007", lambda: slow_settings("tenant-007", loads))
        times.append((time.perf_counter() - t0) * 1000)

    threads = [threading.Thread(target=request) for _ in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    cold_loads = loads[0]
    t0 = time.perf_counter()
    for _ in range(200):
        c.get("settings:tenant-007", lambda: slow_settings("tenant-007", loads))
    warm_us = (time.perf_counter() - t0) / 200 * 1e6
    print(f"cache stampede: 50 requests at once on a cold key -> {cold_loads} database queries "
          f"(slowest request {max(times):.0f} ms)")
    print(f"warm reads: 200 more requests at {warm_us:,.1f} us each -> {loads[0] - cold_loads} more database queries")


def handle(job: dict, done: sqlite3.Connection, rng: random.Random) -> None:
    """Send a webhook for a finished call. Idempotent: a job id is recorded with the side effect."""
    if job.get("poison"):
        raise ValueError("this job can never succeed (bad payload)")
    if rng.random() < 0.1:
        raise SystemExit("worker crashed mid-job")      # simulated crash: no ack, no fail
    done.execute("INSERT OR IGNORE INTO done (job_id) VALUES (?)", (job["job_id"],))


def workers() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        q = jobqueue.JobQueue(Path(tmp) / "jobs.db", lock_seconds=0.3, max_deliveries=4)
        q.receive()   # raises NotImplementedError on the starter, before any thread starts
        for i in range(500):
            q.enqueue({"job_id": i, "poison": i % 100 == 0})
        done_path = Path(tmp) / "done.db"
        setup = sqlite3.connect(done_path)
        setup.execute("CREATE TABLE done (job_id INTEGER PRIMARY KEY)")
        setup.close()
        attempts = [0]
        lock = threading.Lock()

        def worker(seed: int) -> None:
            rng = random.Random(seed)
            done = sqlite3.connect(done_path, isolation_level=None, timeout=30)
            idle_since = time.time()
            while time.time() - idle_since < 1.0:
                msg = q.receive()
                if msg is None:
                    time.sleep(0.02)
                    continue
                idle_since = time.time()
                with lock:
                    attempts[0] += 1
                try:
                    handle(msg.body, done, rng)
                    q.ack(msg.id)
                except SystemExit:
                    continue                    # crashed: the lock will expire and someone retries
                except ValueError:
                    q.fail(msg.id)
            done.close()

        t0 = time.perf_counter()
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        conn = sqlite3.connect(done_path)
        finished = conn.execute("SELECT COUNT(*) FROM done").fetchone()[0]
        conn.close()
        counts = q.counts()
        print(f"queue: 500 jobs (5 poison), 4 workers, 10% of attempts crash -> {finished} done once, "
              f"{counts['dead']} dead-lettered, {counts['waiting']} left, {attempts[0]} attempts, "
              f"{time.perf_counter() - t0:.1f} s")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--redis", help="redis:// or rediss:// URL to use instead of the in-memory cache")
    args = parser.parse_args()
    backend = cache_mod.RedisBackend(args.redis) if args.redis else cache_mod.MemoryBackend()
    if args.redis:
        backend.delete("settings:tenant-007")
    stampede(backend)
    try:
        workers()
    except NotImplementedError as exc:
        print(f"queue: not written yet ({exc})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
