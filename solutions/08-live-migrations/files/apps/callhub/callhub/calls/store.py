"""SQL for call sessions. Private to the calls module."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

# REFERENCE SOLUTION for module 08. The app sets these at startup from
# CALLHUB_DEST_WRITE and CALLHUB_DEST_READ.
#   write "old":  destination only (before the migration)
#   write "both": destination AND the new columns (from step 2 until the contract step)
#   read  "old":  answer from destination
#   read  "new":  answer from the new columns (step 4; roll back by setting "old" again)
DEST_WRITE_MODE = "old"
DEST_READ_MODE = "old"


def parse_destination(value: str) -> tuple[str, str]:
    if value.startswith("queue:"):
        return "queue", value[len("queue:"):]
    if value.startswith("sip:"):
        return "sip", value[len("sip:"):]
    if value.startswith("+"):
        return "phone", value
    raise ValueError(f"unknown destination: {value!r}")


def compose_destination(kind: str, value: str) -> str:
    return {"queue": "queue:", "sip": "sip:", "phone": ""}[kind] + value

COLUMNS = (
    "id, tenant_id, destination, routed_queue, status, provider_call_id, metadata, "
    "created_at, updated_at, answered_at, ended_at, duration_seconds, destination_type, destination_value"
)


def to_json(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "object": "call_session",
        "destination": _read_destination(row),
        "routed_queue": row["routed_queue"],
        "status": row["status"],
        "provider_call_id": row["provider_call_id"],
        "metadata": json.loads(row["metadata"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "answered_at": row["answered_at"],
        "ended_at": row["ended_at"],
        "duration_seconds": row["duration_seconds"],
    }


def _read_destination(row: sqlite3.Row) -> str:
    if DEST_READ_MODE == "new" and row["destination_type"] is not None:
        return compose_destination(row["destination_type"], row["destination_value"])
    return row["destination"]  # read "old", or a row the backfill has not reached yet


def insert(conn: sqlite3.Connection, values: dict[str, Any]) -> None:
    if DEST_WRITE_MODE in ("both", "new"):
        kind, value = parse_destination(values["destination"])
        conn.execute(
            "INSERT INTO call_sessions (id, tenant_id, destination, destination_type, destination_value, "
            "routed_queue, status, metadata, created_at, updated_at) "
            "VALUES (:id, :tenant_id, :destination, :destination_type, :destination_value, "
            ":routed_queue, :status, :metadata, :created_at, :updated_at)",
            {**values, "destination_type": kind, "destination_value": value},
        )
        return
    conn.execute(
        "INSERT INTO call_sessions (id, tenant_id, destination, routed_queue, status, metadata, created_at, updated_at) "
        "VALUES (:id, :tenant_id, :destination, :routed_queue, :status, :metadata, :created_at, :updated_at)",
        values,
    )


def get(conn: sqlite3.Connection, tenant_id: str, session_id: str) -> sqlite3.Row | None:
    return conn.execute(
        f"SELECT {COLUMNS} FROM call_sessions WHERE tenant_id = ? AND id = ?", (tenant_id, session_id)
    ).fetchone()


def list_for_tenant(conn: sqlite3.Connection, tenant_id: str, limit: int, starting_after: str | None,
                    status: str | None) -> list[sqlite3.Row]:
    sql = f"SELECT {COLUMNS} FROM call_sessions WHERE tenant_id = ?"
    args: list[Any] = [tenant_id]
    if status:
        sql += " AND status = ?"
        args.append(status)
    if starting_after:
        sql += " AND id < ?"
        args.append(starting_after)
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(limit)
    return conn.execute(sql, args).fetchall()


def update_status(conn: sqlite3.Connection, session_id: str, from_status: str, to_status: str,
                  fields: dict[str, Any]) -> bool:
    """Compare-and-set: only update if the status is still `from_status`. Returns True if it changed."""
    sets = ", ".join(f"{name} = :{name}" for name in fields)
    params = {**fields, "id": session_id, "from_status": from_status, "to_status": to_status}
    cursor = conn.execute(
        f"UPDATE call_sessions SET status = :to_status{', ' + sets if sets else ''} "
        "WHERE id = :id AND status = :from_status",
        params,
    )
    return cursor.rowcount == 1


def record_transition(conn: sqlite3.Connection, session_id: str, from_status: str | None, to_status: str, at: str) -> None:
    conn.execute(
        "INSERT INTO call_transitions (call_session_id, from_status, to_status, created_at) VALUES (?, ?, ?, ?)",
        (session_id, from_status, to_status, at),
    )


def queued_batch(conn: sqlite3.Connection, limit: int) -> list[sqlite3.Row]:
    return conn.execute(
        f"SELECT {COLUMNS} FROM call_sessions WHERE status = 'queued' ORDER BY created_at LIMIT ?", (limit,)
    ).fetchall()


def count_by_status(conn: sqlite3.Connection, status: str) -> int:
    return conn.execute("SELECT COUNT(*) FROM call_sessions WHERE status = ?", (status,)).fetchone()[0]


def count_completed(conn: sqlite3.Connection, tenant_id: str, start: str, end: str) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM call_sessions WHERE tenant_id = ? AND status = 'completed' AND ended_at >= ? AND ended_at < ?",
        (tenant_id, start, end),
    ).fetchone()[0]
