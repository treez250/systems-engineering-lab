"""HTTP handlers for /v1/call-sessions."""

from __future__ import annotations

from ..platform import idempotency
from ..platform.http import Request, Response, invalid
from ..platform.pagination import list_response, parse_list_params, unknown_cursor
from . import service, store, versions


def register_routes(app) -> None:
    def create(request: Request) -> Response:
        version = versions.resolve(request)
        body = request.json()
        params = service.validate_create(body)  # bad input fails here, before any key is used
        tenant_id = request.tenant.id

        def operation(conn) -> Response:
            session = service.create(conn, app, tenant_id, params)
            return Response(201, versions.render_call_session(session, version))

        return idempotency.run(
            app.db,
            tenant_id,
            request.header("idempotency-key"),
            idempotency.request_fingerprint("POST", request.path, body, version),
            operation,
            app.settings.idempotency_ttl_seconds,
        )

    def retrieve(request: Request) -> Response:
        version = versions.resolve(request)
        with app.db.read() as conn:
            session = service.get(conn, request.tenant.id, request.params["id"])
        return Response(200, versions.render_call_session(session, version))

    def list_sessions(request: Request) -> Response:
        version = versions.resolve(request)
        params = parse_list_params(request, allowed={"limit", "starting_after", "status"})
        status = params.filters.get("status")
        if status is not None and status not in service.STATUSES:
            raise invalid("parameter_invalid", f"status must be one of: {', '.join(sorted(service.STATUSES))}.", "status")
        with app.db.read() as conn:
            if params.starting_after and store.get(conn, request.tenant.id, params.starting_after) is None:
                raise unknown_cursor(params.starting_after)
            rows = store.list_for_tenant(conn, request.tenant.id, params.limit + 1, params.starting_after, status)
            data = [versions.render_call_session(store.to_json(row), version) for row in rows]
        return list_response("/v1/call-sessions", data, params.limit)

    def change_status(request: Request) -> Response:
        version = versions.resolve(request)
        body = request.json()
        unknown = set(body) - {"to", "duration_seconds"}
        if unknown:
            name = sorted(unknown)[0]
            raise invalid("parameter_unknown", f"Unknown parameter: {name}", name)
        to_status = body.get("to")
        if to_status not in service.STATUSES:
            raise invalid("parameter_invalid", f"to must be one of: {', '.join(sorted(service.STATUSES))}.", "to")
        duration = body.get("duration_seconds")
        if duration is not None and (not isinstance(duration, int) or isinstance(duration, bool) or not 0 <= duration <= 86400):
            raise invalid("parameter_invalid_integer", "duration_seconds must be a whole number from 0 to 86400.", "duration_seconds")
        tenant_id = request.tenant.id
        session_id = request.params["id"]

        def operation(conn) -> Response:
            session = service.transition(conn, app, tenant_id, session_id, to_status, duration_seconds=duration)
            return Response(200, versions.render_call_session(session, version))

        return idempotency.run(
            app.db,
            tenant_id,
            request.header("idempotency-key"),
            idempotency.request_fingerprint("POST", request.path, body, version),
            operation,
            app.settings.idempotency_ttl_seconds,
        )

    app.router.add("POST", "/v1/call-sessions", create)
    app.router.add("GET", "/v1/call-sessions", list_sessions)
    app.router.add("GET", "/v1/call-sessions/{id}", retrieve)
    app.router.add("POST", "/v1/call-sessions/{id}/transition", change_status)
