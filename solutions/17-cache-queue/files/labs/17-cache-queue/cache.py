"""Cache-aside with expiry jitter and stampede protection.

REFERENCE SOLUTION for module 17. Explanation: modules/17-cache-queue/solution.md

Backends are provided: MemoryBackend (in this process) and RedisBackend (Redis or Azure Managed Redis).
Both have get(key) -> bytes | None, set(key, value, ttl_seconds) and delete(key).
"""

from __future__ import annotations

import json
import random
import threading
import time
from typing import Callable


class MemoryBackend:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock, self.data, self.lock = clock, {}, threading.Lock()

    def get(self, key: str) -> bytes | None:
        with self.lock:
            item = self.data.get(key)
            if item is None or item[1] <= self.clock():
                self.data.pop(key, None)
                return None
            return item[0]

    def set(self, key: str, value: bytes, ttl_seconds: float) -> None:
        with self.lock:
            self.data[key] = (value, self.clock() + ttl_seconds)

    def delete(self, key: str) -> None:
        with self.lock:
            self.data.pop(key, None)


class RedisBackend:
    """The same three operations on Redis. Needs ./lab venv. url: redis://127.0.0.1:6380/0, or rediss://... for Azure."""

    def __init__(self, url: str):
        import redis
        self.r = redis.Redis.from_url(url)

    def get(self, key: str) -> bytes | None:
        return self.r.get(key)

    def set(self, key: str, value: bytes, ttl_seconds: float) -> None:
        self.r.set(key, value, px=max(1, int(ttl_seconds * 1000)))

    def delete(self, key: str) -> None:
        self.r.delete(key)


class CacheAside:
    """Look in the cache; on a miss, load from the database and store the result.

    Rules (each has a test):
      1. A hit returns the cached value without calling the loader.
      2. A miss calls loader() once, stores json.dumps(value).encode(), and returns the value.
      3. Expiry gets jitter: ttl * (1 + random.uniform(0, jitter)). Keys loaded together must not all
         expire in the same second, or the database gets hit by all of them at once.
      4. Stampede protection ("single flight"): if 50 threads miss the same key at the same moment, only ONE
         calls the loader; the others wait for its result. Use a lock per key.
      5. invalidate(key) deletes the cached value, so the next read loads fresh data.
    stats counts "hits", "misses" and "loads".
    """

    def __init__(self, backend, ttl_seconds: float = 60.0, jitter: float = 0.1, rng: random.Random | None = None):
        self.backend, self.ttl, self.jitter = backend, ttl_seconds, jitter
        self.rng = rng or random.Random()
        self.stats = {"hits": 0, "misses": 0, "loads": 0}
        self._stats_lock = threading.Lock()
        self._key_locks: dict[str, threading.Lock] = {}
        self._locks_lock = threading.Lock()

    def _count(self, name: str) -> None:
        with self._stats_lock:
            self.stats[name] += 1

    def _lock_for(self, key: str) -> threading.Lock:
        with self._locks_lock:
            return self._key_locks.setdefault(key, threading.Lock())

    def get(self, key: str, loader: Callable[[], object]):
        cached = self.backend.get(key)
        if cached is not None:
            self._count("hits")
            return json.loads(cached)
        self._count("misses")
        with self._lock_for(key):                       # only one thread per key loads; the rest wait here
            cached = self.backend.get(key)              # someone may have loaded it while we waited
            if cached is not None:
                return json.loads(cached)
            self._count("loads")
            value = loader()
            ttl = self.ttl * (1 + self.rng.uniform(0, self.jitter))
            self.backend.set(key, json.dumps(value).encode(), ttl)
            return value

    def invalidate(self, key: str) -> None:
        self.backend.delete(key)
