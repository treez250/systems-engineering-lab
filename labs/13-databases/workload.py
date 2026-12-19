#!/usr/bin/env python3
"""Ask CallHub's five questions two ways: the simple relational way, and with your stores.py.

Usage:  python3 labs/13-databases/workload.py            # builds var/lab13.db if it is missing
        python3 labs/13-databases/workload.py --baseline-only
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import sqlite3
import statistics
import sys
import time
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import baseline  # noqa: E402
import dataset  # noqa: E402

DAY = dataset.DAY
START = dataset.START


ROUND_TRIP_MS = 0.5  # a database server in the same data center, one round trip per query


def count_queries(conn: sqlite3.Connection, fn) -> int:
    counter = [0]
    conn.set_trace_callback(lambda sql: counter.__setitem__(0, counter[0] + (not sql.lstrip().upper().startswith(("BEGIN", "COMMIT")))))
    try:
        fn()
    finally:
        conn.set_trace_callback(None)
    return counter[0]


def timed(fn, repeat: int = 5):
    """Median milliseconds over `repeat` runs, and the last answer."""
    times, answer = [], None
    for _ in range(repeat):
        t0 = time.perf_counter()
        answer = fn()
        times.append((time.perf_counter() - t0) * 1000)
    return statistics.median(times), answer


def load_stores():
    spec = importlib.util.spec_from_file_location("stores", HERE / "stores.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def column_vs_row_bytes(conn: sqlite3.Connection) -> tuple[int, int]:
    """Bytes read to answer "minutes per queue per day": all of every row, or just the 3 columns it needs.
    Both compressed, as analytics databases store them."""
    rows = conn.execute("SELECT * FROM calls").fetchall()
    buf = io.StringIO()
    csv.writer(buf).writerows(rows)
    row_bytes = len(zlib.compress(buf.getvalue().encode(), 6))
    names = [d[0] for d in conn.execute("SELECT * FROM calls LIMIT 1").description]
    needed = [names.index(c) for c in ("queue", "created_at", "duration_seconds")]
    col_bytes = sum(len(zlib.compress("\n".join(str(r[i]) for r in rows).encode(), 6)) for i in needed)
    return row_bytes, col_bytes


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=str(dataset.DEFAULT_DB))
    parser.add_argument("--baseline-only", action="store_true")
    args = parser.parse_args()
    path = Path(args.db)
    if not path.exists():
        dataset.build(path)
    conn = sqlite3.connect(path)
    end = START + 30 * DAY
    hub = "+15550001234"

    stores = None if args.baseline_only else load_stores()
    if stores:
        try:
            stores.build_search_index(conn)
            stores.build_rollup(conn, START)
            conn.commit()
        except NotImplementedError as exc:
            print(f"stores.py is not finished yet ({exc}). Showing the baseline only.\n")
            stores = None

    rows = []
    t, base = timed(lambda: baseline.search_like(conn, ["refund", "cancel"]))
    mine = timed(lambda: stores.search(conn, ["refund", "cancel"])) if stores else None
    rows.append(("search: transcripts with refund AND cancel", t, base, mine))
    t, base = timed(lambda: baseline.hops_one_query_per_number(conn, hub, 4), repeat=3)
    mine = timed(lambda: stores.within_hops(conn, hub, 4), repeat=3) if stores else None
    rows.append(("graph: numbers within 4 contacts", t, base, mine))
    graph_queries = count_queries(conn, lambda: baseline.hops_one_query_per_number(conn, hub, 4))
    my_graph_queries = count_queries(conn, lambda: stores.within_hops(conn, hub, 4)) if stores else None
    t, base = timed(lambda: baseline.minutes_by_queue_scan(conn, START, end))
    mine = timed(lambda: stores.minutes_by_queue(conn, START, end)) if stores else None
    rows.append(("analytics: minutes per queue per day", t, base, mine))
    t, base = timed(lambda: [baseline.session_get(conn, f"sess-{i}", START) for i in range(1000)])
    if stores:
        cache = stores.TTLCache(max_items=50_000, clock=lambda: 0.0)
        for key, value in conn.execute("SELECT key, value FROM sessions"):
            cache.set(key, value, 3600)
        mine = timed(lambda: [cache.get(f"sess-{i}") for i in range(1000)])
    else:
        mine = None
    rows.append(("key-value: 1,000 session lookups", t, base, mine))

    print(f"{'question':42}{'relational ms':>15}{'yours ms':>11}{'speedup':>9}  same answer")
    for name, t_base, answer, mine in rows:
        if mine is None:
            print(f"{name:42}{t_base:>15.2f}{'-':>11}{'-':>9}  -")
        else:
            t_mine, my_answer = mine
            same = "yes" if my_answer == answer else "NO"
            print(f"{name:42}{t_base:>15.2f}{t_mine:>11.2f}{t_base / max(t_mine, 1e-6):>8.0f}x  {same}")
    print(f"\n{len(rows[0][2])} calls match refund AND cancel; {len(rows[1][2])} numbers within 4 contacts of {hub}.")
    line = f"Graph: the relational way sent {graph_queries:,} queries"
    if my_graph_queries is not None:
        line += f"; yours sent {my_graph_queries}"
    print(line + f". With a database server {ROUND_TRIP_MS} ms away, each query adds a round trip: "
          f"{graph_queries * ROUND_TRIP_MS:.0f} ms of waiting" + (f" versus {my_graph_queries * ROUND_TRIP_MS:.1f} ms." if my_graph_queries is not None else "."))

    keyword = baseline.search_like(conn, ["refund"])
    refund_ids = {r[0] for r in conn.execute("SELECT DISTINCT call_id FROM labels WHERE intent = 'refund'")}
    print(f"\nMeaning vs keywords: {len(refund_ids):,} calls ask for money back; a keyword search for 'refund' finds "
          f"{len(keyword & refund_ids):,} of them ({len(keyword & refund_ids) / len(refund_ids):.0%}).")
    if stores:
        docs = dict(conn.execute("SELECT id, transcript FROM calls LIMIT 5000"))
        hits = stores.top_k("customer wants their money back", docs, 50)
        print(f"Vector top 50 for 'customer wants their money back': "
              f"{sum(1 for h in hits if h in refund_ids)} ask for money back; "
              f"{sum(1 for h in hits if 'refund' not in docs[h])} never say 'refund'.")

    row_b, col_b = column_vs_row_bytes(conn)
    print(f"\nRows vs columns: answering 'minutes per queue per day' reads {row_b / 1e6:.2f} MB stored row by row "
          f"(every column, transcripts included), or {col_b / 1e6:.2f} MB stored column by column "
          f"(only queue, created_at, duration): {row_b / col_b:.1f}x less. Both compressed.")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
