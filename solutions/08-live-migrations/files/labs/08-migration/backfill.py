#!/usr/bin/env python3
"""Backfill destination_type and destination_value for existing call sessions, while CallHub keeps running.

REFERENCE SOLUTION for module 08. Explanation: modules/08-live-migrations/solution.md

The change: one text column  destination = "sip:alice@example.com"
becomes two:                 destination_type = "sip", destination_value = "alice@example.com"
Kinds: "queue:sales" -> ("queue", "sales");  "+15551234567" -> ("phone", "+15551234567");
       "sip:alice@example.com" -> ("sip", "alice@example.com").

Usage:
  python3 labs/08-migration/backfill.py run --batch 500 --pause 0.05
  python3 labs/08-migration/backfill.py verify
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB = ROOT / "var" / "callhub.db"
DEFAULT_CHECKPOINT = ROOT / "var" / "backfill-checkpoint.json"


def parse_destination(value: str) -> tuple[str, str]:
    """Split a destination string into (type, value). Raise ValueError for anything else."""
    if value.startswith("queue:"):
        return "queue", value[len("queue:"):]
    if value.startswith("sip:"):
        return "sip", value[len("sip:"):]
    if value.startswith("+"):
        return "phone", value
    raise ValueError(f"unknown destination: {value!r}")


def compose_destination(kind: str, value: str) -> str:
    """The reverse of parse_destination: compose_destination(*parse_destination(x)) == x."""
    prefixes = {"queue": "queue:", "sip": "sip:", "phone": ""}
    if kind not in prefixes:
        raise ValueError(f"unknown destination type: {kind!r}")
    return prefixes[kind] + value


def backfill_batch(conn: sqlite3.Connection, after_rowid: int, batch_size: int) -> tuple[int | None, int]:
    """Fill the new columns for up to batch_size rows with rowid > after_rowid, in rowid order.

    Return (last rowid looked at, rows updated). Return (None, 0) when no rows are left.
    Rules:
      * one short transaction per batch: never hold the write lock for long
      * only touch rows whose destination_type IS NULL, so a re-run changes nothing
        and rows written by the new code (dual write) are left alone
    `conn` is in autocommit mode (isolation_level=None).
    """
    rows = conn.execute(
        "SELECT rowid, destination FROM call_sessions WHERE rowid > ? AND destination_type IS NULL "
        "ORDER BY rowid LIMIT ?",
        (after_rowid, batch_size),
    ).fetchall()
    if not rows:
        return None, 0
    conn.execute("BEGIN IMMEDIATE")
    try:
        updated = 0
        for rowid, destination in rows:
            kind, value = parse_destination(destination)
            # "AND destination_type IS NULL" again: a live write may have filled it since we read.
            updated += conn.execute(
                "UPDATE call_sessions SET destination_type = ?, destination_value = ? "
                "WHERE rowid = ? AND destination_type IS NULL",
                (kind, value, rowid),
            ).rowcount
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return rows[-1][0], updated


def verify(conn: sqlite3.Connection) -> dict:
    """Compare old and new for every row. Return
    {"rows": total, "missing": rows with NULL new columns, "mismatched": rows where
     compose_destination(type, value) != destination, "ok": missing == 0 and mismatched == 0}.
    """
    total = missing = mismatched = 0
    for destination, kind, value in conn.execute(
            "SELECT destination, destination_type, destination_value FROM call_sessions"):
        total += 1
        if kind is None or value is None:
            missing += 1
        elif compose_destination(kind, value) != destination:
            mismatched += 1
    return {"rows": total, "missing": missing, "mismatched": mismatched, "ok": missing == 0 and mismatched == 0}


def chunk_checksums(conn: sqlite3.Connection, chunk_size: int) -> list[dict]:
    """MODULE 08 CHALLENGE. Split rows into rowid-ordered chunks of chunk_size. For each chunk return
    {"first_rowid", "last_rowid", "old": hash of the old destinations, "new": hash of the composed new ones}.
    Equal hashes mean the chunk matches. Comparing hashes lets two databases (or two services) check
    millions of rows by exchanging a few hundred numbers.
    """
    import hashlib

    chunks: list[dict] = []
    current: dict | None = None
    for rowid, destination, kind, value in conn.execute(
            "SELECT rowid, destination, destination_type, destination_value FROM call_sessions ORDER BY rowid"):
        if current is None or current["count"] == chunk_size:
            if current:
                chunks.append(current)
            current = {"first_rowid": rowid, "count": 0, "old_h": hashlib.sha256(), "new_h": hashlib.sha256()}
        composed = compose_destination(kind, value) if kind is not None and value is not None else "<missing>"
        current["old_h"].update(f"{rowid}:{destination}\n".encode())
        current["new_h"].update(f"{rowid}:{composed}\n".encode())
        current["last_rowid"] = rowid
        current["count"] += 1
    if current:
        chunks.append(current)
    return [{"first_rowid": c["first_rowid"], "last_rowid": c["last_rowid"],
             "old": c["old_h"].hexdigest(), "new": c["new_h"].hexdigest()} for c in chunks]


def connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=30, isolation_level=None)
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


def run(db_path: Path, batch_size: int, pause_seconds: float, checkpoint: Path, max_batches: int | None = None,
        progress: bool = False) -> dict:
    """Backfill everything, saving progress after each batch so a crash can resume."""
    conn = connect(db_path)
    after = json.loads(checkpoint.read_text())["after_rowid"] if checkpoint.exists() else 0
    total = batches = 0
    slowest_ms = 0.0
    started = time.time()
    try:
        while max_batches is None or batches < max_batches:
            t0 = time.perf_counter()
            last, updated = backfill_batch(conn, after, batch_size)
            slowest_ms = max(slowest_ms, (time.perf_counter() - t0) * 1000)
            if last is None:
                break
            after, total, batches = last, total + updated, batches + 1
            checkpoint.parent.mkdir(parents=True, exist_ok=True)
            checkpoint.write_text(json.dumps({"after_rowid": after}))
            if progress and batches % 20 == 0:
                print(f"  batch {batches}: up to rowid {after}, {total} rows updated")
            time.sleep(pause_seconds)  # leave room for live traffic
    finally:
        conn.close()
    return {"batches": batches, "updated": total, "after_rowid": after, "seconds": round(time.time() - started, 2),
            "slowest_batch_ms": round(slowest_ms, 1)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["run", "verify", "reset-checkpoint"])
    parser.add_argument("--db", default=str(DEFAULT_DB))
    parser.add_argument("--batch", type=int, default=500)
    parser.add_argument("--pause", type=float, default=0.05)
    parser.add_argument("--checkpoint", default=str(DEFAULT_CHECKPOINT))
    args = parser.parse_args()
    if args.command == "reset-checkpoint":
        Path(args.checkpoint).unlink(missing_ok=True)
        print("checkpoint removed")
        return 0
    if args.command == "run":
        print(json.dumps(run(Path(args.db), args.batch, args.pause, Path(args.checkpoint), progress=True), indent=2))
        return 0
    conn = connect(Path(args.db))
    try:
        result = verify(conn)
    finally:
        conn.close()
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
