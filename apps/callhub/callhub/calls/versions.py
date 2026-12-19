"""API versions for call-session responses.

MODULE 01 CHALLENGE (Stripe: API design) - you add version 2026-09-01.

Clients pin a version with the header `CallHub-Version: 2026-01-01`.
Old clients must keep working when the response shape changes.

STARTER VERSION: there is one version, and the header is ignored.
"""

from __future__ import annotations

from typing import Any

from ..platform.http import Request

DEFAULT_VERSION = "2026-01-01"
SUPPORTED_VERSIONS = (DEFAULT_VERSION,)


def resolve(request: Request) -> str:
    """Pick the version for this request."""
    return DEFAULT_VERSION


def render_call_session(obj: dict[str, Any], version: str) -> dict[str, Any]:
    """Shape a call session for the given version."""
    return obj
