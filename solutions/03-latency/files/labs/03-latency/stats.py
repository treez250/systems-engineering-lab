"""Latency statistics: percentiles, summaries and histograms.

REFERENCE SOLUTION for module 03. Explanation: modules/03-latency/solution.md

Nearest-rank percentile: sort; rank = ceil(p / 100 * n), at least 1; answer = sorted[rank - 1].
Every answer is a value that was really measured.
"""

from __future__ import annotations

import bisect
import math
from typing import Sequence


def _rank(p: float, n: int) -> int:
    # round() removes floating point noise: 99.9 / 100 * 1000 is 999.0000000000001, not 999.
    return max(1, math.ceil(round(p / 100 * n, 9)))


def percentile(samples: Sequence[float], p: float) -> float:
    if not samples:
        raise ValueError("percentile of no samples")
    if not 0 <= p <= 100:
        raise ValueError("p must be between 0 and 100")
    ordered = sorted(samples)
    return ordered[_rank(p, len(ordered)) - 1]


def summarize(samples: Sequence[float]) -> dict[str, float]:
    if not samples:
        raise ValueError("summary of no samples")
    ordered = sorted(samples)  # sort once, then read ranks directly

    def rank(p: float) -> float:
        return ordered[_rank(p, len(ordered)) - 1]

    return {
        "count": len(ordered),
        "min": ordered[0],
        "mean": sum(ordered) / len(ordered),
        "p50": rank(50),
        "p95": rank(95),
        "p99": rank(99),
        "p99_9": rank(99.9),
        "max": ordered[-1],
    }


def histogram(samples: Sequence[float], edges: Sequence[float]) -> list[int]:
    counts = [0] * (len(edges) + 1)
    for x in samples:
        counts[bisect.bisect_left(edges, x)] += 1  # x == edge lands in that edge's bucket
    return counts
