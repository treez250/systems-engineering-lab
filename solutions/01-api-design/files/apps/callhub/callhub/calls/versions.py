"""API versions for call-session responses.

REFERENCE SOLUTION for the module 01 challenge.

Clients pin a version with the header `CallHub-Version`. Each breaking change is
one small function that turns the previous shape into the next. A response is
built in the newest internal shape (2026-01-01 here), then every change up to
the client's version is applied in order. Old clients never see new shapes.
"""

from __future__ import annotations

from typing import Any, Callable

from ..platform.http import Request, invalid

DEFAULT_VERSION = "2026-01-01"


def _duration_in_milliseconds(obj: dict[str, Any]) -> dict[str, Any]:
    """2026-09-01: duration_seconds becomes duration_ms."""
    obj = dict(obj)
    seconds = obj.pop("duration_seconds", None)
    obj["duration_ms"] = None if seconds is None else seconds * 1000
    return obj


# (version that introduced the change, the change). Keep in date order.
CHANGES: list[tuple[str, Callable[[dict[str, Any]], dict[str, Any]]]] = [
    ("2026-09-01", _duration_in_milliseconds),
]
SUPPORTED_VERSIONS = (DEFAULT_VERSION, *(version for version, _ in CHANGES))


def resolve(request: Request) -> str:
    """The header wins. No header means the default version."""
    version = request.header("callhub-version")
    if version is None:
        return DEFAULT_VERSION
    if version not in SUPPORTED_VERSIONS:
        raise invalid("api_version_invalid",
                      f"Unknown CallHub-Version {version!r}. Supported: {', '.join(SUPPORTED_VERSIONS)}.")
    return version


def render_call_session(obj: dict[str, Any], version: str) -> dict[str, Any]:
    for since, change in CHANGES:
        if version >= since:  # ISO dates compare correctly as strings
            obj = change(obj)
    return obj
