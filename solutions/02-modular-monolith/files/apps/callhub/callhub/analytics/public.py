"""The analytics module's public interface (module 02 challenge, reference solution).

It learns about calls only through the event bus. It never reads call tables.
That is what would let it move to its own service later: swap the in-process
subscription for a queue consumer, and nothing else changes.
"""

from __future__ import annotations

from ..platform.http import Request, Response


def register_routes(app) -> None:
    def on_call_created(conn, event: dict) -> None:
        session = event["session"]
        conn.execute(
            "INSERT INTO analytics_queue_hourly (tenant_id, queue, hour, calls) VALUES (?, ?, ?, 1) "
            "ON CONFLICT (tenant_id, queue, hour) DO UPDATE SET calls = calls + 1",
            (event["tenant_id"], session["routed_queue"] or "unrouted", session["created_at"][:13]),
        )

    app.events.subscribe("call_session.created", on_call_created)

    def queues(request: Request) -> Response:
        with app.db.read() as conn:
            rows = conn.execute(
                "SELECT queue, SUM(calls) AS calls FROM analytics_queue_hourly WHERE tenant_id = ? "
                "GROUP BY queue ORDER BY calls DESC, queue",
                (request.tenant.id,),
            ).fetchall()
        return Response(200, {"object": "list", "url": "/v1/analytics/queues",
                              "data": [{"queue": r["queue"], "calls": r["calls"]} for r in rows], "has_more": False})

    app.router.add("GET", "/v1/analytics/queues", queues)
