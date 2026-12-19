#!/usr/bin/env python3
"""Add synthetic historical call sessions straight into the database, so the backfill has real work.

Usage:  python3 labs/08-migration/seed_history.py --rows 200000
Run ./lab setup first. Synthetic data only: no real numbers or people.
"""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def destination(rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.5:
        return f"+1555{rng.randint(1000000, 9999999)}"
    if roll < 0.8:
        return f"queue:{rng.choice(['sales', 'support', 'billing', 'returns'])}"
    return f"sip:agent{rng.randint(1, 5000)}@pbx.example"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=200_000)
    parser.add_argument("--db", default=str(ROOT / "var" / "callhub.db"))
    args = parser.parse_args()
    rng = random.Random(8)
    conn = sqlite3.connect(args.db, isolation_level=None)
    now = time.time()
    batch = []
    conn.execute("BEGIN")
    for i in range(args.rows):
        moment = now - (args.rows - i) * 30
        ts = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(moment))
        session_id = f"cs_{int(moment * 1000):012x}{rng.getrandbits(40):010x}"  # same shape as CallHub's ids
        batch.append((session_id, "demo-company", destination(rng), "general", "completed", "{}", ts, ts))
        if len(batch) == 5000:
            conn.executemany("INSERT INTO call_sessions (id, tenant_id, destination, routed_queue, status, metadata, created_at, updated_at) "
                             "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", batch)
            batch.clear()
    if batch:
        conn.executemany("INSERT INTO call_sessions (id, tenant_id, destination, routed_queue, status, metadata, created_at, updated_at) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", batch)
    conn.execute("COMMIT")
    print(f"added {args.rows} historical call sessions; table now has {conn.execute('SELECT COUNT(*) FROM call_sessions').fetchone()[0]} rows")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
