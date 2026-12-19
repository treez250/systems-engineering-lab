#!/usr/bin/env python3
"""Send realistic traffic to CallHub and report what happened.

Closed loop: each worker sends a request, waits for the answer, then sends the next.

Usage:
  ./lab load --duration 30 --concurrency 8
  ./lab load --steps 1,2,4,8,16,32 --duration 10          # ramp: one row per concurrency level
  ./lab load --duration 60 --mix create=5,get=3,list=1,lifecycle=1 --out results/load.json

Creates use Idempotency-Key and retry on errors and dropped connections, so a
retry never makes a second call (once module 01 is done).
"""

from __future__ import annotations

import argparse
import http.client
import json
import math
import random
import sys
import threading
import time
import uuid
from collections import Counter
from urllib.parse import urlsplit

DEFAULT_KEY = "sk_test_demo_company_local_only"
DESTINATIONS = ["+15551234567", "+18005550100", "+442071234567", "queue:sales", "queue:support", "sip:alice@partner.example"]


def nearest_rank(values: list[float], p: float) -> float:
    ordered = sorted(values)
    return ordered[max(1, math.ceil(round(p / 100 * len(ordered), 9))) - 1] if ordered else float("nan")


class Worker(threading.Thread):
    def __init__(self, host: str, port: int, key: str, mix: list[tuple[str, int]], deadline: float, stats: "Stats", seed: int):
        super().__init__(daemon=True)
        self.host, self.port, self.key, self.mix, self.deadline, self.stats = host, port, key, mix, deadline, stats
        self.rng = random.Random(seed)
        self.conn: http.client.HTTPConnection | None = None
        self.known: list[str] = []

    def request(self, op: str, method: str, path: str, body: dict | None = None, headers: dict | None = None):
        send = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json", **(headers or {})}
        payload = json.dumps(body).encode() if body is not None else None
        started = time.perf_counter()
        try:
            if self.conn is None:
                self.conn = http.client.HTTPConnection(self.host, self.port, timeout=30)
            self.conn.request(method, path, body=payload, headers=send)
            response = self.conn.getresponse()
            raw = response.read()
            status = response.status
            parsed = json.loads(raw) if raw and raw[:1] in b"{[" else None
            if response.getheader("Connection", "").lower() == "close":
                self.conn.close()
                self.conn = None
        except (OSError, http.client.HTTPException) as exc:
            if self.conn:
                self.conn.close()
            self.conn = None
            status, parsed = 0, {"error": {"code": type(exc).__name__}}
        self.stats.record(op, status, (time.perf_counter() - started) * 1000,
                          (parsed or {}).get("error", {}).get("code") if isinstance(parsed, dict) else None)
        return status, parsed

    def create(self) -> str | None:
        body = {"destination": self.rng.choice(DESTINATIONS)}
        key = f"load-{uuid.uuid4()}"
        for attempt in range(4):
            status, parsed = self.request("create", "POST", "/v1/call-sessions", body, {"Idempotency-Key": key})
            if status in (200, 201):
                self.known.append(parsed["id"])
                self.known = self.known[-200:]
                return parsed["id"]
            if status not in (0, 409, 429) and status < 500:
                return None
            self.stats.retries += 1
            time.sleep(min(2.0, 0.05 * 2 ** attempt) * self.rng.random())
        return None

    def run(self) -> None:
        ops, weights = zip(*self.mix)
        while time.time() < self.deadline:
            op = self.rng.choices(ops, weights)[0]
            if op == "create" or not self.known:
                self.create()
            elif op == "get":
                self.request("get", "GET", f"/v1/call-sessions/{self.rng.choice(self.known)}")
            elif op == "list":
                self.request("list", "GET", "/v1/call-sessions?limit=20")
            elif op == "lifecycle":
                session_id = self.create()
                if session_id:
                    for step in ("ringing", "in_progress", "completed"):
                        body = {"to": step, "duration_seconds": self.rng.randint(5, 600)} if step == "completed" else {"to": step}
                        self.request("transition", "POST", f"/v1/call-sessions/{session_id}/transition", body)
        if self.conn:
            self.conn.close()


class Stats:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.latencies: dict[str, list[float]] = {}
        self.statuses: Counter[str] = Counter()
        self.errors: Counter[str] = Counter()
        self.retries = 0

    def record(self, op: str, status: int, ms: float, code: str | None) -> None:
        with self.lock:
            self.latencies.setdefault(op, []).append(ms)
            self.statuses[f"{status // 100}xx" if status else "conn"] += 1
            if code:
                self.errors[code] += 1


def run_step(host: str, port: int, key: str, mix, concurrency: int, duration: float, seed: int) -> dict:
    stats = Stats()
    deadline = time.time() + duration
    workers = [Worker(host, port, key, mix, deadline, stats, seed + i) for i in range(concurrency)]
    started = time.perf_counter()
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    elapsed = time.perf_counter() - started
    everything = [ms for values in stats.latencies.values() for ms in values]
    return {
        "concurrency": concurrency,
        "seconds": round(elapsed, 2),
        "requests": len(everything),
        "throughput_rps": round(len(everything) / elapsed, 1),
        "p50_ms": round(nearest_rank(everything, 50), 2),
        "p95_ms": round(nearest_rank(everything, 95), 2),
        "p99_ms": round(nearest_rank(everything, 99), 2),
        "max_ms": round(max(everything), 2) if everything else None,
        "statuses": dict(stats.statuses),
        "errors": dict(stats.errors),
        "retries": stats.retries,
        "by_operation": {op: {"count": len(v), "p50_ms": round(nearest_rank(v, 50), 2), "p99_ms": round(nearest_rank(v, 99), 2)}
                         for op, v in sorted(stats.latencies.items())},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--key", default=DEFAULT_KEY)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--steps", help="comma-separated concurrency levels, run one after another")
    parser.add_argument("--duration", type=float, default=10, help="seconds per step")
    parser.add_argument("--mix", default="create=5,get=3,list=1,lifecycle=1")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", help="write the results as JSON to this file")
    args = parser.parse_args()

    parts = urlsplit(args.url)
    mix = [(name, int(weight)) for name, weight in (item.split("=") for item in args.mix.split(","))]
    levels = [int(x) for x in args.steps.split(",")] if args.steps else [args.concurrency]
    print(f"{'workers':>8}{'req/s':>9}{'p50 ms':>9}{'p95 ms':>9}{'p99 ms':>9}{'max ms':>9}  statuses")
    results = []
    for level in levels:
        row = run_step(parts.hostname or "127.0.0.1", parts.port or 80, args.key, mix, level, args.duration, args.seed)
        results.append(row)
        print(f"{level:>8}{row['throughput_rps']:>9}{row['p50_ms']:>9}{row['p95_ms']:>9}{row['p99_ms']:>9}{row['max_ms']:>9}  "
              f"{row['statuses']}{'  errors ' + str(row['errors']) if row['errors'] else ''}")
    if args.out:
        with open(args.out, "w") as handle:
            json.dump({"url": args.url, "mix": args.mix, "steps": results}, handle, indent=2)
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
