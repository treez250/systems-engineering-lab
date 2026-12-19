"""SQL for the tenants table. Private to the tenants module."""

from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass

from ..platform import clock


@dataclass(frozen=True)
class Tenant:
    id: str
    name: str
    webhook_url: str | None
    webhook_secret: str | None


def hash_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode()).hexdigest()


def _row(row: sqlite3.Row | None) -> Tenant | None:
    if row is None:
        return None
    return Tenant(row["id"], row["name"], row["webhook_url"], row["webhook_secret"])


def insert(conn: sqlite3.Connection, tenant_id: str, name: str, api_key: str) -> Tenant:
    conn.execute(
        "INSERT INTO tenants (id, name, api_key_hash, created_at) VALUES (?, ?, ?, ?)",
        (tenant_id, name, hash_key(api_key), clock.iso()),
    )
    return Tenant(tenant_id, name, None, None)


def by_key(conn: sqlite3.Connection, api_key: str) -> Tenant | None:
    return _row(conn.execute("SELECT * FROM tenants WHERE api_key_hash = ?", (hash_key(api_key),)).fetchone())


def by_id(conn: sqlite3.Connection, tenant_id: str) -> Tenant | None:
    return _row(conn.execute("SELECT * FROM tenants WHERE id = ?", (tenant_id,)).fetchone())


def set_webhook(conn: sqlite3.Connection, tenant_id: str, url: str | None, secret: str | None) -> None:
    conn.execute("UPDATE tenants SET webhook_url = ?, webhook_secret = ? WHERE id = ?", (url, secret, tenant_id))
