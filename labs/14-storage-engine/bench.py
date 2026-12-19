#!/usr/bin/env python3
"""Measure your LogKV against SQLite (a B-tree) on the same work, then crash it on purpose.

Usage:  python3 labs/14-storage-engine/bench.py
Writes its files to a temporary folder and deletes them.
"""

from __future__ import annotations

import os
import random
import sqlite3
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kvstore import LogKV  # noqa: E402

N = 20_000
VALUE = os.urandom(100)


def per_op_us(fn, count: int) -> float:
    t0 = time.perf_counter()
    fn()
    return (time.perf_counter() - t0) / count * 1e6


def main() -> int:
    rng = random.Random(14)
    keys = [f"call:{i:08d}".encode() for i in range(N)]
    lookups = [rng.choice(keys) for _ in range(5000)]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        kv = LogKV(tmp / "calls.log")
        put_us = per_op_us(lambda: [kv.put(k, VALUE) for k in keys], N)
        sync_us = per_op_us(lambda: [kv.put(f"sync:{i}".encode(), VALUE, sync=True) for i in range(300)], 300)
        get_times = []
        for k in lookups:
            t0 = time.perf_counter()
            kv.get(k)
            get_times.append((time.perf_counter() - t0) * 1e6)

        db = sqlite3.connect(tmp / "calls.db", isolation_level=None)
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA synchronous = NORMAL")
        db.execute("CREATE TABLE kv (k BLOB PRIMARY KEY, v BLOB) WITHOUT ROWID")
        sql_put_us = per_op_us(lambda: [db.execute("INSERT OR REPLACE INTO kv VALUES (?, ?)", (k, VALUE)) for k in keys], N)
        sql_get = []
        for k in lookups:
            t0 = time.perf_counter()
            db.execute("SELECT v FROM kv WHERE k = ?", (k,)).fetchone()
            sql_get.append((time.perf_counter() - t0) * 1e6)

        print(f"{'operation':40}{'LogKV':>12}{'SQLite B-tree':>16}")
        print(f"{'write, no fsync (us)':40}{put_us:>12.1f}{sql_put_us:>16.1f}")
        print(f"{'write, fsync every record (us)':40}{sync_us:>12.1f}{'-':>16}")
        print(f"{'read by key, median (us)':40}{statistics.median(get_times):>12.1f}{statistics.median(sql_get):>16.1f}")

        before = kv.file_size()
        for k in keys[: N // 2]:
            kv.put(k, VALUE)                       # overwrite half: the old copies become garbage
        for k in keys[N // 2: N // 2 + 2000]:
            kv.delete(k)
        grown = kv.file_size()
        t0 = time.perf_counter()
        kv.compact()
        compact_ms = (time.perf_counter() - t0) * 1000
        print(f"\nfile after {N:,} writes: {before / 1e6:.2f} MB; after overwriting half and deleting 2,000: "
              f"{grown / 1e6:.2f} MB; after compaction: {kv.file_size() / 1e6:.2f} MB ({compact_ms:.0f} ms)")

        good = kv.get(keys[-1])
        kv.close()
        with open(tmp / "calls.log", "ab") as f:
            f.write(b"\x00\x01\x02 half a record from a crash")
        size_with_tear = (tmp / "calls.log").stat().st_size
        kv = LogKV(tmp / "calls.log")
        print(f"crash test: appended a torn record; reopened: {len(kv.keys()):,} keys, last value intact: "
              f"{kv.get(keys[-1]) == good}, file cut from {size_with_tear:,} to {kv.file_size():,} bytes")
        kv.close()
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
