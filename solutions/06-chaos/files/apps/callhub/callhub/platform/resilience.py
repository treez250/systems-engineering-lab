"""Timeouts, retries with backoff and jitter, and a circuit breaker.

REFERENCE SOLUTION for module 06. Explanation: modules/06-chaos/solution.md

Timeouts live in the client that makes the network call (see calls/provider.py).
These helpers decide what happens after a failure.
"""

from __future__ import annotations

import random
import threading
import time
from typing import Callable, TypeVar

T = TypeVar("T")


class CircuitOpenError(RuntimeError):
    """Raised instead of calling a dependency that is known to be failing."""


def backoff_delay(attempt: int, base_seconds: float, cap_seconds: float, rand: Callable[[], float] = random.random) -> float:
    """Full jitter: uniform between 0 and min(cap, base * 2 ** (attempt - 1)).

    Jitter matters as much as the backoff. Without it, every client that failed
    at the same moment retries at the same moment, again and again.
    """
    return rand() * min(cap_seconds, base_seconds * 2 ** (attempt - 1))


def retry(fn: Callable[[], T], attempts: int = 3, base_seconds: float = 0.2, cap_seconds: float = 2.0,
          retryable: Callable[[BaseException], bool] = lambda exc: True,
          sleep: Callable[[float], None] = time.sleep, rand: Callable[[], float] = random.random) -> T:
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:
            if attempt == attempts or not retryable(exc) or isinstance(exc, CircuitOpenError):
                raise
            sleep(backoff_delay(attempt, base_seconds, cap_seconds, rand))
    raise AssertionError("unreachable")


class CircuitBreaker:
    """closed -> open after `failure_threshold` failures in a row; open -> half_open after `reset_seconds`;
    half_open lets one call through: success closes the circuit, failure opens it again."""

    def __init__(self, failure_threshold: int = 5, reset_seconds: float = 10.0,
                 clock: Callable[[], float] = time.monotonic):
        self.failure_threshold = failure_threshold
        self.reset_seconds = reset_seconds
        self.clock = clock
        self.state = "closed"
        self.failures = 0
        self.opened_at = 0.0
        self._lock = threading.Lock()

    def call(self, fn: Callable[[], T]) -> T:
        with self._lock:
            if self.state == "open":
                if self.clock() - self.opened_at < self.reset_seconds:
                    raise CircuitOpenError("circuit open: not calling a dependency that keeps failing")
                self.state = "half_open"  # this caller is the trial
        try:
            result = fn()
        except Exception:
            with self._lock:
                self.failures += 1
                if self.state == "half_open" or self.failures >= self.failure_threshold:
                    self.state = "open"
                    self.opened_at = self.clock()
            raise
        with self._lock:
            self.state = "closed"
            self.failures = 0
        return result
