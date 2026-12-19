"""A tiny in-process event bus for domain events.

A module publishes a fact ("call_session.completed") without knowing who listens.
Handlers run inside the publisher's database transaction, so they commit or roll
back together with the change that caused them.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from typing import Any, Callable

Listener = Callable[[sqlite3.Connection, dict[str, Any]], None]


class EventBus:
    def __init__(self) -> None:
        self._listeners: dict[str, list[Listener]] = defaultdict(list)

    def subscribe(self, event_type: str, listener: Listener) -> None:
        self._listeners[event_type].append(listener)

    def publish(self, conn: sqlite3.Connection, event_type: str, payload: dict[str, Any]) -> None:
        for listener in self._listeners.get(event_type, []):
            listener(conn, payload)
