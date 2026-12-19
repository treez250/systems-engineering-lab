"""Readable, time-ordered ids such as cs_0193f2c4a1b2000a3f9c1e.

Layout: 12 hex digits of milliseconds, 4 hex digits of a counter, 6 random hex digits.
The counter makes ids strictly increasing even when many are made in the same
millisecond, so "newest first" by id is always right. (Without it, two calls made
in the same millisecond sorted by their random part, which is any order.)
"""

from __future__ import annotations

import secrets
import threading

from . import clock

_lock = threading.Lock()
_last_millis = -1
_counter = 0


def new_id(prefix: str) -> str:
    global _last_millis, _counter
    with _lock:
        millis = int(clock.now() * 1000)
        if millis <= _last_millis:
            millis = _last_millis        # same millisecond (or the clock stepped back): keep counting
            _counter += 1
            if _counter > 0xFFFF:        # 65,536 ids in one millisecond: borrow the next one
                millis += 1
                _counter = 0
        else:
            _counter = 0
        _last_millis = millis
        return f"{prefix}_{millis:012x}{_counter:04x}{secrets.token_hex(3)}"


def new_request_id() -> str:
    return new_id("req")
