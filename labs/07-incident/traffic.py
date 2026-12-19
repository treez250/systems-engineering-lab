#!/usr/bin/env python3
"""Steady traffic with a live timeline, for the incident exercise.

Prints one line every 5 seconds and writes results/07-incident/timeline.csv.
About 20% of calls go to SIP extensions on the customer's PBX, like real traffic.

Usage:  python3 labs/07-incident/traffic.py            (Ctrl-C to stop)
        python3 labs/07-incident/traffic.py --seconds 60
"""

from __future__ import annotations

import argparse
import csv
import http.client
import json
import math
import random
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KEY = "sk_test_demo_company_local_only"
PBX_USERS = ["frontdeskreceptionmain", "warehousedispatchnight", "afterhoursnurselinepager", "billingescalationsteam", "conferenceroomnorthwing"]


def destination(rng: random.Random) -> str:
    if rng.random() < 0.2:
        return f"sip:{rng.choice(PBX_USERS)}{rng.randint(1, 9)}@pbx.example"
    return rng.choice(["+15551234567", "+18005550100", "+442071234567", "queue:sales"])


class Window:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.latencies: list[float] = []
        self.errors = 0

    def add(self, ms: float, ok: bool) -> None:
        with self.lock:
            self.latencies.append(ms)
            self.errors += 0 if ok else 1

    def take(self) -> tuple[list[float], int]:
        with self.lock:
            out = (self.latencies, self.errors)
            self.latencies, self.errors = [], 0
            return out


def worker(port: int, window: Window, stop: threading.Event, seed: int) -> None:
    rng = random.Random(seed)
    conn = None
    while not stop.is_set():
        started = time.perf_counter()
        ok = False
        try:
            conn = conn or http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("POST", "/v1/call-sessions", body=json.dumps({"destination": destination(rng)}),
                         headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"})
            response = conn.getresponse()
            response.read()
            ok = response.status < 500
        except (OSError, http.client.HTTPException):
            if conn:
                conn.close()
            conn = None
        window.add((time.perf_counter() - started) * 1000, ok)
        time.sleep(0.05)


def pct(values: list[float], p: float) -> float:
    ordered = sorted(values)
    return ordered[max(1, math.ceil(p / 100 * len(ordered))) - 1] if ordered else 0.0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seconds", type=float, default=0, help="stop after this long (0 = until Ctrl-C)")
    args = parser.parse_args()
    out_dir = ROOT / "results" / "07-incident"
    out_dir.mkdir(parents=True, exist_ok=True)
    window, stop = Window(), threading.Event()
    threads = [threading.Thread(target=worker, args=(args.port, window, stop, i), daemon=True) for i in range(args.workers)]
    for t in threads:
        t.start()
    started = time.time()
    with open(out_dir / "timeline.csv", "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["time_utc", "requests", "errors", "p50_ms", "p99_ms", "max_ms"])
        print(f"{'time (UTC)':10}{'requests':>10}{'errors':>8}{'p50 ms':>9}{'p99 ms':>9}{'max ms':>9}")
        try:
            while not args.seconds or time.time() - started < args.seconds:
                time.sleep(5)
                values, errors = window.take()
                stamp = time.strftime("%H:%M:%S", time.gmtime())
                row = [stamp, len(values), errors, round(pct(values, 50), 1), round(pct(values, 99), 1), round(max(values, default=0), 1)]
                writer.writerow(row)
                handle.flush()
                print(f"{row[0]:10}{row[1]:>10}{row[2]:>8}{row[3]:>9}{row[4]:>9}{row[5]:>9}")
        except KeyboardInterrupt:
            pass
    stop.set()
    print(f"timeline saved to {(out_dir / 'timeline.csv').relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
