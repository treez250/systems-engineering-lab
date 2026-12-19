"""Tail latency under fan-out, and hedged requests.

REFERENCE SOLUTION for the module 03 challenge.
"""

from __future__ import annotations

import random
from typing import Callable


def p_any_slow(p_slow: float, n: int) -> float:
    # The chance that none is slow is (1 - p_slow) ** n. Anything else means at least one is.
    return 1 - (1 - p_slow) ** n


def simulate_fanout(n: int, trials: int, draw: Callable[[random.Random], float], rng: random.Random,
                    hedge_after_ms: float | None = None) -> list[float]:
    totals = []
    for _ in range(trials):
        slowest = 0.0
        for _ in range(n):
            latency = draw(rng)
            if hedge_after_ms is not None and latency > hedge_after_ms:
                latency = min(latency, hedge_after_ms + draw(rng))
            slowest = max(slowest, latency)
        totals.append(slowest)
    return totals
