"""What the customer's webhook receiver does with each event.

REFERENCE SOLUTION for the module 06 challenge.

The record "I processed event X" and the business action commit in ONE
transaction. If the action ran, the record exists; if the record exists, the
action ran. A second delivery finds the record and does nothing.
"""

from __future__ import annotations

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS processed_events (event_id TEXT PRIMARY KEY, processed_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS monthly_totals (tenant TEXT PRIMARY KEY, completed_calls INTEGER NOT NULL);
"""


def setup(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


def handle_event(conn: sqlite3.Connection, event: dict, now: float) -> bool:
    if event.get("type") != "call_session.completed":
        return False
    conn.execute("BEGIN IMMEDIATE")
    try:
        claimed = conn.execute(
            "INSERT OR IGNORE INTO processed_events (event_id, processed_at) VALUES (?, ?)", (event["id"], now)
        ).rowcount
        if claimed:
            conn.execute(
                "INSERT INTO monthly_totals (tenant, completed_calls) VALUES ('demo', 1) "
                "ON CONFLICT (tenant) DO UPDATE SET completed_calls = completed_calls + 1"
            )
        conn.execute("COMMIT")
        return bool(claimed)
    except BaseException:
        conn.execute("ROLLBACK")
        raise
