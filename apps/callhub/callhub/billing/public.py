"""The billing module's public interface."""

from __future__ import annotations

from ..platform.http import Request, Response, invalid
from .usage import record_usage, usage_summary

__all__ = ["record_usage", "register_routes"]


def register_routes(app) -> None:
    def get_usage(request: Request) -> Response:
        start = request.query.get("from")
        end = request.query.get("to")
        if not start or not end:
            raise invalid("parameter_missing", "Send both from and to, for example from=2026-01-01&to=2026-02-01.", "from" if not start else "to")
        with app.db.read() as conn:
            return Response(200, usage_summary(conn, request.tenant.id, start, end))

    app.router.add("GET", "/v1/usage", get_usage)
