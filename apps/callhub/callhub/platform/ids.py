"""Readable, roughly time-ordered ids such as cs_0193f2c4a1b2e8c1d4f9a0."""

from __future__ import annotations

import secrets

from . import clock


def new_id(prefix: str) -> str:
    millis = int(clock.now() * 1000)
    return f"{prefix}_{millis:012x}{secrets.token_hex(5)}"


def new_request_id() -> str:
    return new_id("req")
