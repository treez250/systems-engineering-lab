"""One place to read the time, so tests can move it forward."""

from __future__ import annotations

import time
from datetime import datetime, timezone

_offset_seconds = 0.0


def now() -> float:
    """Seconds since the epoch, plus any test offset."""
    return time.time() + _offset_seconds


def advance(seconds: float) -> None:
    """Move the clock forward. Tests use this to expire idempotency keys."""
    global _offset_seconds
    _offset_seconds += seconds


def reset() -> None:
    global _offset_seconds
    _offset_seconds = 0.0


def iso(ts: float | None = None) -> str:
    """UTC timestamp with milliseconds, for example 2026-01-05T10:00:00.123Z."""
    ts = now() if ts is None else ts
    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def parse_iso(value: str) -> float:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()
