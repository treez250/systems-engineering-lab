"""The notifications module's public interface."""

from __future__ import annotations

import sqlite3
from typing import Any

from ..platform.http import Request, Response
from ..platform.pagination import list_response, parse_list_params, unknown_cursor
from ..tenants.public import get_tenant
from . import store
from .worker import DeliveryWorker

__all__ = ["record_event", "register_routes", "DeliveryWorker"]


def record_event(conn: sqlite3.Connection, tenant_id: str, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
    """Write an event in the caller's transaction (the transactional outbox).

    The event and the change that caused it commit together, or not at all.
    A worker sends the webhook later. Nothing here talks to the network.
    """
    event = store.insert_event(conn, tenant_id, event_type, data)
    tenant = get_tenant(conn, tenant_id)
    if tenant is not None and tenant.webhook_url:
        store.insert_delivery(conn, event["id"], tenant_id, tenant.webhook_url)
    return event


def register_routes(app) -> None:
    def list_events(request: Request) -> Response:
        params = parse_list_params(request, allowed={"limit", "starting_after"})
        with app.db.read() as conn:
            if params.starting_after and not store.event_exists(conn, request.tenant.id, params.starting_after):
                raise unknown_cursor(params.starting_after)
            rows = store.list_events(conn, request.tenant.id, params.limit + 1, params.starting_after)
        return list_response("/v1/events", rows, params.limit)

    app.router.add("GET", "/v1/events", list_events)
