"""Thread-safe counters and latency buckets, exposed at GET /metrics."""

from __future__ import annotations

import threading
from collections import Counter

BUCKETS_MS = [5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000]


class Metrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests: Counter[tuple[str, int]] = Counter()
        self.latency: Counter[tuple[str, str]] = Counter()
        self.counters: Counter[str] = Counter()
        self.gauges: dict[str, float] = {}

    def observe_request(self, route: str, status: int, latency_ms: float) -> None:
        bucket = next((f"le_{b}" for b in BUCKETS_MS if latency_ms <= b), "le_inf")
        with self._lock:
            self.requests[(route, status)] += 1
            self.latency[(route, bucket)] += 1

    def incr(self, name: str, amount: int = 1) -> None:
        with self._lock:
            self.counters[name] += amount

    def set_gauge(self, name: str, value: float) -> None:
        with self._lock:
            self.gauges[name] = value

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "requests": [
                    {"route": route, "status": status, "count": count}
                    for (route, status), count in sorted(self.requests.items())
                ],
                "latency_buckets": [
                    {"route": route, "bucket": bucket, "count": count}
                    for (route, bucket), count in sorted(self.latency.items())
                ],
                "counters": dict(sorted(self.counters.items())),
                "gauges": dict(sorted(self.gauges.items())),
            }
