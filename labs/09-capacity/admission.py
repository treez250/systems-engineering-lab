"""Admission control for the fan-out service: what happens when work arrives faster than it leaves.

MODULE 09 (WhatsApp: scale with a small team) - you write BoundedQueue. Tests: ./lab check 09

STARTER VERSION: an unbounded queue. Under overload it accepts everything, so the
queue, the memory and the wait all grow without limit. Nobody is told to slow down.

Target: a queue with a maximum depth. When full, offer() returns False at once,
and the service answers 429 Too Many Requests with a Retry-After the caller can use.
"""

from __future__ import annotations

import queue
import threading
from typing import Any


class BoundedQueue:
    def __init__(self, max_depth: int):
        self.max_depth = max_depth
        self._q: queue.Queue = queue.Queue()  # STARTER: no maxsize
        self.rejected = 0

    def offer(self, item: Any) -> bool:
        """Add item if there is room. Return False (and count it) when full. Never block."""
        self._q.put(item)
        return True

    def offer_many(self, items: list[Any]) -> bool:
        """All or nothing: add every item, or none of them if they do not all fit."""
        for item in items:
            self._q.put(item)
        return True

    def take(self, timeout: float | None = None) -> Any:
        """Remove and return the oldest item. Raise queue.Empty after timeout seconds."""
        return self._q.get(timeout=timeout)

    def depth(self) -> int:
        return self._q.qsize()

    def retry_after_seconds(self, drain_per_second: float) -> int:
        """How long a rejected caller should wait: time to drain the queue, at least 1 second."""
        return 1


class FairQueue:
    """MODULE 09 CHALLENGE: one tenant's flood must not starve the others.

    offer(tenant, item) has a per-tenant limit; take() serves tenants in turn (round robin).
    """

    def __init__(self, max_depth_per_tenant: int):
        self.max_depth_per_tenant = max_depth_per_tenant

    def offer(self, tenant: str, item: Any) -> bool:
        raise NotImplementedError("Module 09 challenge: implement FairQueue")

    def take(self, timeout: float | None = None) -> tuple[str, Any]:
        raise NotImplementedError("Module 09 challenge: implement FairQueue")

    def depth(self, tenant: str | None = None) -> int:
        raise NotImplementedError("Module 09 challenge: implement FairQueue")
