"""Timeouts, retries with backoff and jitter, and a circuit breaker.

MODULE 06 (Netflix: chaos engineering) - you build these.

STARTER VERSION: every helper just calls the function once. No retry, no
backoff, no breaker. The dialer wraps every provider call in these helpers,
so your changes take effect without touching the dialer.
"""

from __future__ import annotations

import random
import time
from typing import Callable, TypeVar

T = TypeVar("T")


class CircuitOpenError(RuntimeError):
    """Raised instead of calling a dependency that is known to be failing."""


def backoff_delay(attempt: int, base_seconds: float, cap_seconds: float, rand: Callable[[], float] = random.random) -> float:
    """Delay before retry number `attempt` (1 = first retry).

    Target behavior ("full jitter"): a random value between 0 and
    min(cap, base * 2 ** (attempt - 1)).
    """
    return 0.0


def retry(fn: Callable[[], T], attempts: int = 3, base_seconds: float = 0.2, cap_seconds: float = 2.0,
          retryable: Callable[[BaseException], bool] = lambda exc: True,
          sleep: Callable[[float], None] = time.sleep, rand: Callable[[], float] = random.random) -> T:
    """Call fn. On a retryable error, wait backoff_delay and try again, up to `attempts` calls in total."""
    return fn()


class CircuitBreaker:
    """Stop calling a failing dependency for a while, then test it with one call.

    closed    -> calls pass through. `failure_threshold` failures in a row open it.
    open      -> calls fail fast with CircuitOpenError until `reset_seconds` pass.
    half_open -> one trial call. Success closes it. Failure opens it again.
    """

    def __init__(self, failure_threshold: int = 5, reset_seconds: float = 10.0,
                 clock: Callable[[], float] = time.monotonic):
        self.failure_threshold = failure_threshold
        self.reset_seconds = reset_seconds
        self.clock = clock
        self.state = "closed"

    def call(self, fn: Callable[[], T]) -> T:
        return fn()
