"""Tail latency under fan-out, and hedged requests.

MODULE 03 CHALLENGE - you write both functions. Tests: ./lab check 03

A request that waits for N backends is as slow as the slowest one. If each
backend is slow 1% of the time, a request to 100 backends is slow most of the time.
"""

from __future__ import annotations

import random
from typing import Callable


def p_any_slow(p_slow: float, n: int) -> float:
    """Chance that at least one of n independent backends is slow, when each is slow with chance p_slow."""
    raise NotImplementedError("Module 03 challenge: implement p_any_slow()")


def simulate_fanout(n: int, trials: int, draw: Callable[[random.Random], float], rng: random.Random,
                    hedge_after_ms: float | None = None) -> list[float]:
    """Latency of `trials` requests that each wait for n backends.

    draw(rng) returns one backend's latency in ms.
    With hedge_after_ms set: if a backend has not answered by hedge_after_ms, send a
    second copy to another replica at that moment. That backend's latency becomes
    min(first, hedge_after_ms + second). Return one total latency per request.
    """
    raise NotImplementedError("Module 03 challenge: implement simulate_fanout()")
