"""The tenants module's public interface. Other modules import only this file."""

from __future__ import annotations

import sqlite3
from urllib.parse import urlsplit

from ..platform.http import ApiError, Request, Response, invalid, new_secret
from . import store
from .store import Tenant

__all__ = ["Tenant", "authenticate", "create_tenant", "get_tenant", "register_routes"]


def authenticate(conn: sqlite3.Connection, request: Request) -> Tenant:
    """The tenant always comes from the API key, never from the request body."""
    header = request.header("authorization") or ""
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise ApiError(401, "authentication_error", "missing_api_key", "Send your API key as: Authorization: Bearer <key>.")
    tenant = store.by_key(conn, token.strip())
    if tenant is None:
        raise ApiError(401, "authentication_error", "invalid_api_key", "That API key is not valid.")
    return tenant


def create_tenant(conn: sqlite3.Connection, tenant_id: str, name: str, api_key: str) -> Tenant:
    return store.insert(conn, tenant_id, name, api_key)


def get_tenant(conn: sqlite3.Connection, tenant_id: str) -> Tenant | None:
    return store.by_id(conn, tenant_id)


def register_routes(app) -> None:
    def set_webhook_endpoint(request: Request) -> Response:
        body = request.json()
        url = body.get("url")
        unknown = set(body) - {"url"}
        if unknown:
            raise invalid("parameter_unknown", f"Unknown parameter: {sorted(unknown)[0]}", sorted(unknown)[0])
        if url is None:
            with app.db.transaction() as conn:
                store.set_webhook(conn, request.tenant.id, None, None)
            return Response(200, {"object": "webhook_endpoint", "url": None, "secret": None})
        parts = urlsplit(url) if isinstance(url, str) else None
        if not parts or parts.scheme not in ("http", "https") or not parts.netloc:
            raise invalid("url_invalid", "url must be an http or https URL.", "url")
        secret = new_secret("whsec")
        with app.db.transaction() as conn:
            store.set_webhook(conn, request.tenant.id, url, secret)
        return Response(200, {"object": "webhook_endpoint", "url": url, "secret": secret})

    app.router.add("POST", "/v1/webhook-endpoint", set_webhook_endpoint)
