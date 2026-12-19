"""Call-session rules: validation, the state machine, and side effects."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

from ..notifications.public import record_event
from ..platform import clock, faults, ids
from ..platform.http import ApiError, invalid, not_found
from . import store

# Allowed status changes. Anything else is rejected with 409 invalid_transition.
TRANSITIONS: dict[str, set[str]] = {
    "queued": {"ringing", "canceled", "failed"},
    "ringing": {"in_progress", "canceled", "failed"},
    "in_progress": {"completed", "failed"},
}
TERMINAL = {"completed", "failed", "canceled"}
STATUSES = set(TRANSITIONS) | TERMINAL

DESTINATION = re.compile(
    r"^(queue:[a-z0-9][a-z0-9-]{0,63}"          # a queue name
    r"|\+[1-9][0-9]{6,14}"                       # an E.164 phone number
    r"|sip:[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,190})$"  # a SIP address
)
CREATE_PARAMS = {"destination", "metadata"}


def validate_create(body: dict[str, Any]) -> dict[str, Any]:
    unknown = set(body) - CREATE_PARAMS
    if unknown:
        name = sorted(unknown)[0]
        raise invalid("parameter_unknown", f"Unknown parameter: {name}. The tenant comes from your API key.", name)
    destination = body.get("destination")
    if destination is None:
        raise invalid("parameter_missing", "destination is required.", "destination")
    if not isinstance(destination, str) or not DESTINATION.match(destination):
        raise invalid(
            "destination_invalid",
            "destination must look like queue:sales, +15551234567 or sip:alice@example.com.",
            "destination",
        )
    metadata = body.get("metadata", {})
    if not isinstance(metadata, dict) or len(metadata) > 20:
        raise invalid("metadata_invalid", "metadata must be an object with at most 20 keys.", "metadata")
    for key, value in metadata.items():
        if not isinstance(value, str) or len(key) > 40 or len(value) > 500:
            raise invalid("metadata_invalid", "metadata keys are at most 40 characters and values are strings of at most 500.", "metadata")
    return {"destination": destination, "metadata": metadata}


def create(conn: sqlite3.Connection, app, tenant_id: str, params: dict[str, Any]) -> dict[str, Any]:
    now = clock.iso()
    values = {
        "id": ids.new_id("cs"),
        "tenant_id": tenant_id,
        "destination": params["destination"],
        "routed_queue": app.routing.route(params["destination"]),
        "status": "queued",
        "metadata": json.dumps(params["metadata"], sort_keys=True),
        "created_at": now,
        "updated_at": now,
    }
    store.insert(conn, values)
    faults.maybe_fail(app.settings.fault, "create_call_after_insert")
    store.record_transition(conn, values["id"], None, "queued", now)
    session = store.to_json(store.get(conn, tenant_id, values["id"]))
    record_event(conn, tenant_id, "call_session.created", session)
    app.events.publish(conn, "call_session.created", {"tenant_id": tenant_id, "session": session})
    return session


def get(conn: sqlite3.Connection, tenant_id: str, session_id: str) -> dict[str, Any]:
    row = store.get(conn, tenant_id, session_id)
    if row is None:
        raise not_found(f"No such call session: {session_id}")
    return store.to_json(row)


def transition(conn: sqlite3.Connection, app, tenant_id: str, session_id: str, to_status: str,
               provider_call_id: str | None = None, duration_seconds: int | None = None) -> dict[str, Any]:
    row = store.get(conn, tenant_id, session_id)
    if row is None:
        raise not_found(f"No such call session: {session_id}")
    current = row["status"]
    if to_status not in TRANSITIONS.get(current, set()):
        raise ApiError(409, "invalid_request_error", "invalid_transition",
                       f"A call session cannot move from {current} to {to_status}.", "to")
    now = clock.iso()
    fields: dict[str, Any] = {"updated_at": now}
    if provider_call_id:
        fields["provider_call_id"] = provider_call_id
    if to_status == "in_progress":
        fields["answered_at"] = now
    if to_status in TERMINAL:
        fields["ended_at"] = now
    if to_status == "completed":
        if duration_seconds is None:
            answered = clock.parse_iso(row["answered_at"]) if row["answered_at"] else clock.now()
            duration_seconds = max(0, round(clock.now() - answered))
        fields["duration_seconds"] = duration_seconds
    if not store.update_status(conn, session_id, current, to_status, fields):
        raise ApiError(409, "invalid_request_error", "concurrent_update", "The call session changed. Read it and try again.")
    store.record_transition(conn, session_id, current, to_status, now)
    session = store.to_json(store.get(conn, tenant_id, session_id))
    if to_status == "completed":
        # Billing listens for this fact. Calls does not know billing exists.
        app.events.publish(conn, "call_session.completed", {
            "tenant_id": tenant_id, "call_session_id": session_id, "duration_seconds": duration_seconds,
        })
    record_event(conn, tenant_id, f"call_session.{to_status}", session)
    return session
