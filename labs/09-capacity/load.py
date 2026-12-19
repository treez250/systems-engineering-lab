#!/usr/bin/env python3
"""Step the publish rate up and watch where the fan-out service bends.

Open loop: publishes go out on a timetable whether or not earlier ones finished,
the way real users behave. (A closed loop slows down when the server does, and hides overload.)

Usage:
  python3 labs/09-capacity/load.py                                  # starts its own service
  python3 labs/09-capacity/load.py --rates 10,20,40,80 --seconds 8 --workers 8
  python3 labs/09-capacity/load.py --url http://127.0.0.1:8095      # against a service you started
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import platform
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fanout  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def get_stats(host: str, port: int) -> dict:
    conn = http.client.HTTPConnection(host, port, timeout=10)
    conn.request("GET", "/stats")
    data = json.loads(conn.getresponse().read())
    conn.close()
    return data


def publisher(host: str, port: int, rate: float, seconds: float, counts: dict, lock: threading.Lock) -> None:
    conn = http.client.HTTPConnection(host, port, timeout=10)
    interval = 1.0 / rate
    next_at = time.perf_counter()
    end = next_at + seconds
    while next_at < end:
        delay = next_at - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
        try:
            conn.request("POST", "/publish", body=b'{"topic":"agents","message":"call waiting"}',
                         headers={"Content-Type": "application/json"})
            status = conn.getresponse()
            status.read()
            key = "accepted" if status.status == 202 else "rejected" if status.status == 429 else "error"
        except (OSError, http.client.HTTPException):
            conn.close()
            conn = http.client.HTTPConnection(host, port, timeout=10)
            key = "error"
        with lock:
            counts[key] = counts.get(key, 0) + 1
        next_at += interval
    conn.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url")
    parser.add_argument("--rates", default="10,20,30,40,60,80", help="publishes per second, one step each")
    parser.add_argument("--seconds", type=float, default=8)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--fanout", type=int, default=50)
    parser.add_argument("--sink-ms", type=float, default=5)
    parser.add_argument("--max-depth", type=int, default=5000)
    parser.add_argument("--publishers", type=int, default=4, help="parallel publishing connections")
    parser.add_argument("--save", action="store_true", help="write results/09-capacity.json")
    args = parser.parse_args()

    if args.url:
        parts = urlsplit(args.url)
        host, port = parts.hostname, parts.port
    else:
        server, _service = fanout.start(args.workers, args.fanout, args.sink_ms, args.max_depth)
        host, port = "127.0.0.1", server.server_address[1]
        ceiling = args.workers * 1000 / args.sink_ms
        print(f"service: {args.workers} workers x 1000/{args.sink_ms:g} ms = {ceiling:.0f} deliveries/s ceiling; "
              f"fan-out {args.fanout} -> {ceiling / args.fanout:.0f} publishes/s ceiling")

    print(f"{'pub/s':>6}{'accepted':>10}{'429s':>7}{'deliv/s':>9}{'depth':>8}{'p99 ms':>10}{'rss MB':>8}")
    rows = []
    for rate in [float(r) for r in args.rates.split(",")]:
        counts: dict = {}
        lock = threading.Lock()
        threads = [threading.Thread(target=publisher, args=(host, port, rate / args.publishers, args.seconds, counts, lock))
                   for _ in range(args.publishers)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        s = get_stats(host, port)
        row = {"publish_rate": rate, **counts, **s}
        rows.append(row)
        print(f"{rate:>6.0f}{counts.get('accepted', 0):>10}{counts.get('rejected', 0):>7}{s['deliveries_per_second']:>9.0f}"
              f"{s['queue_depth']:>8}{s['latency_p99_ms']:>10.0f}{s['rss_mb']:>8.0f}")
    if args.save:
        machine = {"platform": platform.platform(), "cpus": os.cpu_count(), "python": sys.version.split()[0]}
        out = ROOT / "results" / "09-capacity.json"
        out.write_text(json.dumps({"machine": machine, "settings": vars(args), "steps": rows}, indent=2))
        print(f"saved {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
