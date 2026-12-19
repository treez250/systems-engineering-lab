"""Admission control for the fan-out service.

REFERENCE SOLUTION for module 09. Explanation: modules/09-capacity/solution.md

A bounded queue turns overload into a fast, honest "not now" (429) instead of a
slow, silent "eventually" (an ever-growing queue). The wait inside the queue is
capped at roughly max_depth / drain rate. That is Little's Law used as a design tool.
"""

from __future__ import annotations

import math
import queue
import threading
from collections import deque
from typing import Any


class BoundedQueue:
    def __init__(self, max_depth: int):
        self.max_depth = max_depth
        self._items: deque = deque()
        self._cond = threading.Condition()
        self.rejected = 0

    def offer(self, item: Any) -> bool:
        return self.offer_many([item])

    def offer_many(self, items: list[Any]) -> bool:
        with self._cond:
            if len(self._items) + len(items) > self.max_depth:
                self.rejected += 1
                return False
            self._items.extend(items)
            self._cond.notify(len(items))
            return True

    def take(self, timeout: float | None = None) -> Any:
        with self._cond:
            if not self._cond.wait_for(lambda: self._items, timeout):
                raise queue.Empty
            return self._items.popleft()

    def depth(self) -> int:
        with self._cond:
            return len(self._items)

    def retry_after_seconds(self, drain_per_second: float) -> int:
        if drain_per_second <= 0:
            return 1
        return max(1, math.ceil(self.depth() / drain_per_second))


class FairQueue:
    """Round robin across tenants, with a limit per tenant. A flood from one tenant fills only its own lane."""

    def __init__(self, max_depth_per_tenant: int):
        self.max_depth_per_tenant = max_depth_per_tenant
        self._lanes: dict[str, deque] = {}
        self._turns: deque[str] = deque()   # tenants that have work, in serving order
        self._cond = threading.Condition()

    def offer(self, tenant: str, item: Any) -> bool:
        with self._cond:
            lane = self._lanes.setdefault(tenant, deque())
            if len(lane) >= self.max_depth_per_tenant:
                return False
            if not lane:
                self._turns.append(tenant)
            lane.append(item)
            self._cond.notify()
            return True

    def take(self, timeout: float | None = None) -> tuple[str, Any]:
        with self._cond:
            if not self._cond.wait_for(lambda: self._turns, timeout):
                raise queue.Empty
            tenant = self._turns.popleft()
            lane = self._lanes[tenant]
            item = lane.popleft()
            if lane:
                self._turns.append(tenant)  # back of the line
            return tenant, item

    def depth(self, tenant: str | None = None) -> int:
        with self._cond:
            if tenant is not None:
                return len(self._lanes.get(tenant, ()))
            return sum(len(lane) for lane in self._lanes.values())
