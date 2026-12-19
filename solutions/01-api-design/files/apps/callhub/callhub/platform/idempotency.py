"""Idempotency keys for POST requests.

MODULE 01 (Stripe: API design) - you build `run()`.

The contract you are implementing (also in docs/api/call-sessions.md):

1. A client may send `Idempotency-Key: <1 to 255 printable characters>` on a POST.
2. The first request with a key runs. Its status code and body are saved.
3. A retry with the same key and the same parameters returns the saved response,
   plus the header `Idempotent-Replayed: true`. The operation does not run again.
4. The same key with different parameters returns
   400 {"error": {"type": "idempotency_error", "code": "idempotency_key_reused"}}.
5. A retry that arrives while the first request is still running returns
   409 {"error": {"type": "idempotency_error", "code": "idempotency_key_in_use"}}
   with `Retry-After: 1`.
6. Keys belong to one tenant. Two tenants can use the same key string safely.
7. Keys expire after `ttl_seconds` (24 hours by default). After that, the same key
   starts a new operation.
8. If the operation fails, nothing it wrote may remain, and the key must be free
   again so a retry can run.
9. A crash between claiming a key and finishing must not lock the key forever.

REFERENCE SOLUTION. Explanation: modules/01-api-design/solution.md
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any, Callable

from . import clock
from .db import Database
from .http import ApiError, Response

LOCK_TIMEOUT_SECONDS = 30.0
MAX_KEY_LENGTH = 255

Operation = Callable[[sqlite3.Connection], Response]


def request_fingerprint(method: str, path: str, body: dict[str, Any], version: str = "") -> str:
    """A stable hash of what the client asked for. Key order in the JSON does not matter.

    The API version is part of it: the same key with a different version is a different request.
    """
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{method} {path} {version}\n{canonical}".encode()).hexdigest()


def validate_key(key: str) -> None:
    if not key or len(key) > MAX_KEY_LENGTH or not key.isprintable():
        raise ApiError(
            400,
            "idempotency_error",
            "idempotency_key_invalid",
            f"Idempotency-Key must be 1 to {MAX_KEY_LENGTH} printable characters.",
        )


def run(
    db: Database,
    tenant_id: str,
    key: str | None,
    fingerprint: str,
    operation: Operation,
    ttl_seconds: int,
) -> Response:
    """Run `operation(conn)` at most once per (tenant_id, key) and return its response.

    Two phases:
      1. Claim the key in a short transaction (or learn it is taken).
      2. Run the operation AND save its response in one transaction.
    Phase 2 is all or nothing, so a crash can never leave half an operation
    behind. That is what makes it safe to take over an abandoned claim.
    """
    if key is None:
        with db.transaction() as conn:
            return operation(conn)
    validate_key(key)

    # Phase 1: claim the key.
    with db.transaction() as conn:
        now = clock.now()
        row = conn.execute(
            "SELECT * FROM idempotency_keys WHERE tenant_id = ? AND key = ?", (tenant_id, key)
        ).fetchone()
        if row is not None and row["expires_at"] <= now:
            conn.execute("DELETE FROM idempotency_keys WHERE tenant_id = ? AND key = ?", (tenant_id, key))
            row = None
        if row is not None:
            if row["request_hash"] != fingerprint:
                raise ApiError(400, "idempotency_error", "idempotency_key_reused",
                               "This Idempotency-Key was already used with different parameters.")
            if row["status"] == "completed":
                return Response(row["response_status"], json.loads(row["response_body"]),
                                {"Idempotent-Replayed": "true"})
            if now - row["locked_at"] < LOCK_TIMEOUT_SECONDS:
                raise ApiError(409, "idempotency_error", "idempotency_key_in_use",
                               "A request with this Idempotency-Key is still running. Retry shortly.",
                               headers={"Retry-After": "1"})
            # The request that claimed this key died. Its phase 2 never committed,
            # so nothing it did survived. Take the claim over.
            conn.execute("UPDATE idempotency_keys SET locked_at = ? WHERE tenant_id = ? AND key = ?",
                         (now, tenant_id, key))
        else:
            conn.execute(
                "INSERT INTO idempotency_keys (tenant_id, key, request_hash, status, locked_at, created_at, expires_at) "
                "VALUES (?, ?, ?, 'in_progress', ?, ?, ?)",
                (tenant_id, key, fingerprint, now, now, now + ttl_seconds),
            )

    # Phase 2: do the work and save the response, together.
    try:
        with db.transaction() as conn:
            response = operation(conn)
            conn.execute(
                "UPDATE idempotency_keys SET status = 'completed', response_status = ?, response_body = ? "
                "WHERE tenant_id = ? AND key = ?",
                (response.status, json.dumps(response.body, sort_keys=True), tenant_id, key),
            )
            return response
    except BaseException:
        # The operation's writes were rolled back. Free the key so a retry can run.
        with db.transaction() as conn:
            conn.execute(
                "DELETE FROM idempotency_keys WHERE tenant_id = ? AND key = ? AND status = 'in_progress'",
                (tenant_id, key),
            )
        raise


def sweep_expired(db: Database) -> int:
    """Delete expired keys. The server calls this once a minute."""
    with db.transaction() as conn:
        cursor = conn.execute("DELETE FROM idempotency_keys WHERE expires_at <= ?", (clock.now(),))
        return cursor.rowcount
