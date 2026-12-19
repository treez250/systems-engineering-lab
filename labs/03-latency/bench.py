#!/usr/bin/env python3
"""Measure real latencies on this machine, from a function call to an HTTP round trip.

Usage:
  python3 labs/03-latency/bench.py              # default sample counts
  python3 labs/03-latency/bench.py --quick      # fewer samples, a few seconds
  python3 labs/03-latency/bench.py --save       # also write results/03-latency.json

Every number is per operation. Very fast operations run in batches, because the
clock itself costs tens of nanoseconds; timing one dict lookup alone would mostly
measure the stopwatch.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "apps" / "callhub"), str(ROOT)]

from stats import summarize  # noqa: E402

EVENT = {"id": "evt_0193f2c4a1b2e8c1d4f9a0", "type": "call_session.completed", "data": {"object": {
    "id": "cs_0193f2c4a1b2e8c1d4f9a1", "destination": "+15551234567", "status": "completed",
    "metadata": {f"key_{i}": "x" * 30 for i in range(12)}, "duration_seconds": 61}}}


def timed(fn, samples: int, inner: int = 1) -> list[float]:
    """Run fn `inner` times per sample. Return microseconds per call, one value per sample."""
    out = []
    for _ in range(samples):
        start = time.perf_counter_ns()
        for _ in range(inner):
            fn()
        out.append((time.perf_counter_ns() - start) / inner / 1000)
    return out


def sqlite_setup(path: Path, synchronous: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, isolation_level=None)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute(f"PRAGMA synchronous = {synchronous}")
    conn.execute("CREATE TABLE IF NOT EXISTS t (id INTEGER PRIMARY KEY, body TEXT)")
    return conn


def run(quick: bool) -> list[dict]:
    n = 200 if quick else 1000
    results = []

    def add(name: str, values: list[float], note: str) -> None:
        results.append({"name": name, "note": note, **summarize(values)})
        print(f"  measured {name}")

    print("Measuring. This takes", "a few seconds." if quick else "under a minute.")
    noop = lambda: None  # noqa: E731
    add("function call", timed(noop, n, inner=1000), "batched x1000")
    table = {f"k{i}": i for i in range(1000)}
    add("dict lookup", timed(lambda: table["k500"], n, inner=1000), "batched x1000")
    add("json.dumps of a 1 KB event", timed(lambda: json.dumps(EVENT), n, inner=20), "batched x20")
    one_kb = os.urandom(1024)
    add("sha256 of 1 KB", timed(lambda: hashlib.sha256(one_kb).digest(), n, inner=50), "batched x50")

    with tempfile.TemporaryDirectory() as tmp:
        conn = sqlite_setup(Path(tmp) / "read.db", "NORMAL")
        conn.executemany("INSERT INTO t (id, body) VALUES (?, ?)", ((i, "x" * 200) for i in range(10000)))
        add("SQLite read by primary key", timed(lambda: conn.execute("SELECT body FROM t WHERE id = 5000").fetchone(), n, inner=10), "warm page cache, batched x10")
        conn.close()
        for mode in ("NORMAL", "FULL"):
            conn = sqlite_setup(Path(tmp) / f"write-{mode}.db", mode)
            counter = iter(range(10**9))
            add(f"SQLite insert + commit, synchronous={mode}",
                timed(lambda: conn.execute("INSERT INTO t (body) VALUES (?)", (f"row {next(counter)}",)), n // 2),
                "FULL waits for the disk (fsync) on every commit" if mode == "FULL" else "WAL, no fsync per commit")
            conn.close()

        from callhub.app import App
        from callhub.platform.config import Settings
        from callhub.platform.http import serve_in_thread
        from callhub.__main__ import seed
        import contextlib, http.client, io
        settings = Settings.from_env(env={}, db_path=Path(tmp) / "callhub.db", log_path=None, port=0, workers=False)
        app = App(settings)
        with contextlib.redirect_stdout(io.StringIO()):
            seed(app.db)
        server, _ = serve_in_thread(app)
        port = server.server_address[1]
        conn = http.client.HTTPConnection("127.0.0.1", port)
        auth = {"Authorization": "Bearer sk_test_demo_company_local_only", "Content-Type": "application/json"}

        def get_health():
            conn.request("GET", "/healthz")
            conn.getresponse().read()

        def create_call():
            conn.request("POST", "/v1/call-sessions", body=b'{"destination":"queue:bench"}', headers=auth)
            conn.getresponse().read()

        add("HTTP GET /healthz over loopback", timed(get_health, n), "keep-alive connection, includes a SQLite read")
        add("HTTP POST /v1/call-sessions", timed(create_call, n // 2), "validation, routing, insert, outbox event, commit")
        print(f"  SQLite connections opened by CallHub during the HTTP rows: {app.db.connections_opened}")
        conn.close()
        server.shutdown()
        server.server_close()
        app.close()

    add("time.sleep(0.001)", timed(lambda: time.sleep(0.001), n // 5), "asks for 1 ms; the OS decides when you wake")
    return results


def show(results: list[dict]) -> None:
    print()
    print(f"{'operation':44}{'p50':>12}{'p95':>12}{'p99':>12}{'max':>12}")
    for r in results:
        cells = "".join(f"{fmt(r[k]):>12}" for k in ("p50", "p95", "p99", "max"))
        print(f"{r['name']:44}{cells}")
    print("\nUnits: ns below 1 us, us below 1 ms, then ms. Samples per row: "
          + ", ".join(sorted({str(int(r['count'])) for r in results})))


def fmt(us: float) -> str:
    if us < 1:
        return f"{us * 1000:.0f} ns"
    if us < 1000:
        return f"{us:.1f} us"
    return f"{us / 1000:.2f} ms"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    results = run(args.quick)
    show(results)
    if args.save:
        machine = {"platform": platform.platform(), "processor": platform.processor() or platform.machine(),
                   "cpus": os.cpu_count(), "python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version}
        out = ROOT / "results" / "03-latency.json"
        out.write_text(json.dumps({"machine": machine, "quick": args.quick, "results": results}, indent=2))
        print(f"\nSaved {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
