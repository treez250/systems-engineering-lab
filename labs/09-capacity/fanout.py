#!/usr/bin/env python3
"""A notification fan-out service: one published message becomes one delivery per subscriber.

POST /publish  {"topic": "agents", "message": "..."}  -> 202 {"deliveries": 50}, or 429 when full
GET  /stats    queue depth, throughput, end-to-end latency, memory

Each delivery "sends" to a subscriber by waiting sink_ms (it stands in for a network call),
so a worker can do about 1000 / sink_ms deliveries a second.

Usage:
  python3 labs/09-capacity/fanout.py --workers 8 --fanout 50 --sink-ms 5 --max-depth 5000
"""

from __future__ import annotations

import argparse
import json
import math
import os
import queue
import resource
import sys
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from admission import BoundedQueue  # noqa: E402


def rss_mb() -> float:
    usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return usage / (1024 * 1024) if sys.platform == "darwin" else usage / 1024  # bytes on macOS, KB on Linux


class Fanout:
    def __init__(self, workers: int, fanout: int, sink_ms: float, max_depth: int):
        self.fanout = fanout
        self.sink_ms = sink_ms
        self.queue = BoundedQueue(max_depth)
        self.lock = threading.Lock()
        self.accepted = self.delivered = self.max_seen_depth = 0
        self.recent: deque[float] = deque(maxlen=20000)   # end-to-end latencies, ms
        self.delivered_times: deque[float] = deque(maxlen=200000)
        self.stopping = threading.Event()
        self.threads = [threading.Thread(target=self.work, daemon=True, name=f"worker-{i}") for i in range(workers)]
        for t in self.threads:
            t.start()

    def publish(self, topic: str, message: str) -> tuple[bool, int]:
        now = time.perf_counter()
        jobs = [(now, topic, i, message) for i in range(self.fanout)]
        ok = self.queue.offer_many(jobs)
        with self.lock:
            if ok:
                self.accepted += 1
            self.max_seen_depth = max(self.max_seen_depth, self.queue.depth())
        return ok, len(jobs)

    def work(self) -> None:
        while not self.stopping.is_set():
            try:
                enqueued, _topic, _subscriber, _message = self.queue.take(timeout=0.2)
            except queue.Empty:
                continue
            time.sleep(self.sink_ms / 1000)  # the "network call" to the subscriber
            done = time.perf_counter()
            with self.lock:
                self.delivered += 1
                self.recent.append((done - enqueued) * 1000)
                self.delivered_times.append(done)

    def drain_rate(self) -> float:
        with self.lock:
            now = time.perf_counter()
            return sum(1 for t in self.delivered_times if now - t <= 2.0) / 2.0

    def stats(self) -> dict:
        rate = self.drain_rate()
        with self.lock:
            ordered = sorted(self.recent)
            pick = lambda p: round(ordered[max(1, math.ceil(p / 100 * len(ordered))) - 1], 1) if ordered else 0.0  # noqa: E731
            return {
                "queue_depth": self.queue.depth(), "max_depth_seen": self.max_seen_depth,
                "accepted_publishes": self.accepted, "rejected_publishes": self.queue.rejected,
                "deliveries": self.delivered, "deliveries_per_second": rate,
                "latency_p50_ms": pick(50), "latency_p99_ms": pick(99),
                "rss_mb": round(rss_mb(), 1), "threads": threading.active_count(),
            }

    def stop(self) -> None:
        self.stopping.set()


def make_handler(service: Fanout):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args) -> None:
            pass

        def reply(self, status: int, body: dict, headers: dict | None = None) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            self.reply(200, service.stats()) if self.path == "/stats" else self.reply(404, {})

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            if self.path != "/publish":
                return self.reply(404, {})
            ok, count = service.publish(body.get("topic", "default"), body.get("message", ""))
            if not ok:
                wait = service.queue.retry_after_seconds(service.drain_rate())
                return self.reply(429, {"error": "busy, retry later"}, {"Retry-After": str(wait)})
            self.reply(202, {"deliveries": count})

    return Handler


def start(workers: int = 8, fanout: int = 50, sink_ms: float = 5, max_depth: int = 5000, port: int = 0):
    service = Fanout(workers, fanout, sink_ms, max_depth)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(service))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, service


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8095)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--fanout", type=int, default=50)
    parser.add_argument("--sink-ms", type=float, default=5)
    parser.add_argument("--max-depth", type=int, default=5000)
    args = parser.parse_args()
    start(args.workers, args.fanout, args.sink_ms, args.max_depth, args.port)
    print(f"fan-out service on http://127.0.0.1:{args.port}  workers={args.workers} fanout={args.fanout} "
          f"sink={args.sink_ms} ms  max_depth={args.max_depth}  pid={os.getpid()}")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
