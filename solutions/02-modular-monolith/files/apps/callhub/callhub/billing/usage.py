"""Usage records and the usage summary. Billing reads only its own table."""

from __future__ import annotations

import sqlite3

from ..platform import clock


def record_usage(conn: sqlite3.Connection, tenant_id: str, call_session_id: str, seconds: int) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO usage_records (tenant_id, call_session_id, seconds, recorded_at) VALUES (?, ?, ?, ?)",
        (tenant_id, call_session_id, seconds, clock.iso()),
    )


def usage_summary(conn: sqlite3.Connection, tenant_id: str, start: str, end: str) -> dict:
    calls, seconds = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(seconds), 0) FROM usage_records "
        "WHERE tenant_id = ? AND recorded_at >= ? AND recorded_at < ?",
        (tenant_id, start, end),
    ).fetchone()
    return {"object": "usage_summary", "from": start, "to": end, "calls": calls, "seconds": seconds}
