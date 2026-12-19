"""SQL for events and webhook deliveries. Private to the notifications module."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from ..platform import clock, ids


def insert_event(conn: sqlite3.Connection, tenant_id: str, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
    event_id = ids.new_id("evt")
    created = clock.iso()
    event = {"id": event_id, "object": "event", "type": event_type, "created_at": created, "data": {"object": data}}
    conn.execute(
        "INSERT INTO events (id, tenant_id, type, payload, created_at) VALUES (?, ?, ?, ?, ?)",
        (event_id, tenant_id, event_type, json.dumps(event, sort_keys=True), created),
    )
    return event


def insert_delivery(conn: sqlite3.Connection, event_id: str, tenant_id: str, url: str) -> None:
    now = clock.now()
    conn.execute(
        "INSERT INTO webhook_deliveries (id, event_id, tenant_id, url, status, attempts, next_attempt_at, created_at) "
        "VALUES (?, ?, ?, ?, 'pending', 0, ?, ?)",
        (ids.new_id("whd"), event_id, tenant_id, url, now, now),
    )


def list_events(conn: sqlite3.Connection, tenant_id: str, limit: int, starting_after: str | None) -> list[dict[str, Any]]:
    if starting_after:
        rows = conn.execute(
            "SELECT payload FROM events WHERE tenant_id = ? AND id < ? ORDER BY id DESC LIMIT ?",
            (tenant_id, starting_after, limit),
        )
    else:
        rows = conn.execute("SELECT payload FROM events WHERE tenant_id = ? ORDER BY id DESC LIMIT ?", (tenant_id, limit))
    return [json.loads(row["payload"]) for row in rows]


def event_exists(conn: sqlite3.Connection, tenant_id: str, event_id: str) -> bool:
    return conn.execute("SELECT 1 FROM events WHERE tenant_id = ? AND id = ?", (tenant_id, event_id)).fetchone() is not None


def claim_due(conn: sqlite3.Connection, limit: int, lease_seconds: float) -> list[sqlite3.Row]:
    """Pick deliveries that are due and push their next attempt into the future (a lease).

    If the process dies mid-send, the lease runs out and another attempt happens.
    That is why delivery is at-least-once, and why receivers must de-duplicate.
    """
    now = clock.now()
    rows = conn.execute(
        "SELECT d.id, d.event_id, d.tenant_id, d.url, d.attempts, e.payload FROM webhook_deliveries d "
        "JOIN events e ON e.id = d.event_id "
        "WHERE d.status = 'pending' AND d.next_attempt_at <= ? ORDER BY d.next_attempt_at LIMIT ?",
        (now, limit),
    ).fetchall()
    for row in rows:
        conn.execute(
            "UPDATE webhook_deliveries SET attempts = attempts + 1, next_attempt_at = ? WHERE id = ?",
            (now + lease_seconds, row["id"]),
        )
    return rows


def mark_succeeded(conn: sqlite3.Connection, delivery_id: str, status_code: int) -> None:
    conn.execute(
        "UPDATE webhook_deliveries SET status = 'succeeded', last_status_code = ?, last_error = NULL, delivered_at = ? WHERE id = ?",
        (status_code, clock.now(), delivery_id),
    )


def mark_failed(conn: sqlite3.Connection, delivery_id: str, status_code: int | None, error: str, retry_at: float | None) -> None:
    if retry_at is None:
        conn.execute(
            "UPDATE webhook_deliveries SET status = 'dead', last_status_code = ?, last_error = ? WHERE id = ?",
            (status_code, error[:500], delivery_id),
        )
    else:
        conn.execute(
            "UPDATE webhook_deliveries SET next_attempt_at = ?, last_status_code = ?, last_error = ? WHERE id = ?",
            (retry_at, status_code, error[:500], delivery_id),
        )


def pending_count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM webhook_deliveries WHERE status = 'pending'").fetchone()[0]
