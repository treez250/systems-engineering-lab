"""What the customer's webhook receiver does with each event.

MODULE 06 CHALLENGE (Netflix: chaos) - make this safe to run twice for one event.

CallHub delivers webhooks AT LEAST once. After a crash or a lost response, the
same event can arrive again. The business action here, adding a completed call
to the customer's monthly total, must happen once per event, never twice.

STARTER VERSION: every delivery runs the action, so a duplicate double-counts.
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
    """Apply one event. Return True if the business action ran, False if it was skipped.

    `conn` is in autocommit mode; open your own transaction with BEGIN IMMEDIATE if you need one.
    """
    if event.get("type") != "call_session.completed":
        return False
    conn.execute(
        "INSERT INTO monthly_totals (tenant, completed_calls) VALUES ('demo', 1) "
        "ON CONFLICT (tenant) DO UPDATE SET completed_calls = completed_calls + 1"
    )
    return True
