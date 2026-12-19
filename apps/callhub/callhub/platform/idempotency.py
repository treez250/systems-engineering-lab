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

Run the checks with:  ./lab check 01
Reference solution:   ./lab solution 01   (try first, peek second)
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

    STARTER VERSION: it ignores the key, so a retry runs the operation again.
    Module 01 replaces this body. Keep the signature.
    """
    if key is not None:
        validate_key(key)
    with db.transaction() as conn:
        return operation(conn)


def sweep_expired(db: Database) -> int:
    """Delete expired keys. The server calls this once a minute."""
    with db.transaction() as conn:
        cursor = conn.execute("DELETE FROM idempotency_keys WHERE expires_at <= ?", (clock.now(),))
        return cursor.rowcount
