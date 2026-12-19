"""The starting point: everything answered from one relational table, the simple way. Provided."""

from __future__ import annotations

import sqlite3


def search_like(conn: sqlite3.Connection, words: list[str]) -> set[int]:
    """Calls whose transcript contains every word: a full scan with LIKE."""
    sql = "SELECT id FROM calls WHERE " + " AND ".join("transcript LIKE ?" for _ in words)
    return {r[0] for r in conn.execute(sql, [f"%{w}%" for w in words])}


def hops_one_query_per_number(conn: sqlite3.Connection, start: str, hops: int) -> set[str]:
    """Numbers reachable within `hops` contacts of start, one query per number (how an ORM often does it)."""
    seen, frontier = {start}, {start}
    for _ in range(hops):
        nxt = set()
        for number in frontier:
            nxt |= {r[0] for r in conn.execute("SELECT b FROM contacts WHERE a = ?", (number,))}
        frontier = nxt - seen
        seen |= frontier
    return seen - {start}


def minutes_by_queue_scan(conn: sqlite3.Connection, start: int, end: int) -> dict[tuple[str, int], float]:
    """Minutes per (queue, day number) for calls created in [start, end): scans every call."""
    rows = conn.execute(
        "SELECT queue, (created_at - ?) / 86400 AS day, SUM(duration_seconds) / 60.0 FROM calls "
        "WHERE created_at >= ? AND created_at < ? GROUP BY queue, day", (start, start, end))
    return {(q, d): round(m, 3) for q, d, m in rows}


def session_get(conn: sqlite3.Connection, key: str, now: float) -> str | None:
    row = conn.execute("SELECT value FROM sessions WHERE key = ? AND expires_at > ?", (key, now)).fetchone()
    return row[0] if row else None
