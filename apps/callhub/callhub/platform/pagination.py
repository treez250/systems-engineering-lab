"""Cursor pagination, Stripe style.

GET /v1/things?limit=10&starting_after=<id of the last item you saw>

Why cursors instead of page numbers: if new rows arrive while a client pages,
OFFSET skips or repeats rows. A cursor says "continue after this exact item".
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .http import Request, Response, invalid

DEFAULT_LIMIT = 10
MAX_LIMIT = 100


@dataclass(frozen=True)
class ListParams:
    limit: int
    starting_after: str | None
    filters: dict[str, str]


def parse_list_params(request: Request, allowed: set[str]) -> ListParams:
    unknown = set(request.query) - allowed
    if unknown:
        name = sorted(unknown)[0]
        raise invalid("parameter_unknown", f"Unknown query parameter: {name}", name)
    raw = request.query.get("limit", str(DEFAULT_LIMIT))
    if not raw.isdigit() or not 1 <= int(raw) <= MAX_LIMIT:
        raise invalid("parameter_invalid_integer", f"limit must be a whole number from 1 to {MAX_LIMIT}.", "limit")
    filters = {k: v for k, v in request.query.items() if k not in ("limit", "starting_after")}
    return ListParams(int(raw), request.query.get("starting_after") or None, filters)


def unknown_cursor(value: str):
    return invalid("resource_missing", f"starting_after refers to an object that does not exist: {value}", "starting_after", 400)


def list_response(url: str, rows: list[dict[str, Any]], limit: int) -> Response:
    """`rows` holds up to limit + 1 items. The extra one only tells us has_more."""
    return Response(200, {"object": "list", "url": url, "data": rows[:limit], "has_more": len(rows) > limit})
