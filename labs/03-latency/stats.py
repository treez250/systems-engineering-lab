"""Latency statistics: percentiles, summaries and histograms.

MODULE 03 (Jeff Dean: latency numbers) - you write these three functions.

Use the nearest-rank definition of a percentile:
  sort the samples; rank = ceil(p / 100 * n), at least 1; answer = sorted[rank - 1].
Examples with the samples 1, 2, ..., 100:  p50 = 50, p95 = 95, p99 = 99, p99.9 = 100.

Why nearest-rank: every answer is a value you really measured. Averaging two
samples can report a latency no request ever had.
"""

from __future__ import annotations

from typing import Sequence


def percentile(samples: Sequence[float], p: float) -> float:
    """The p-th percentile (0 <= p <= 100) by nearest rank. Raise ValueError if samples is empty."""
    raise NotImplementedError("Module 03: implement percentile() in labs/03-latency/stats.py")


def summarize(samples: Sequence[float]) -> dict[str, float]:
    """Return count, min, mean, p50, p95, p99, p99_9 and max."""
    raise NotImplementedError("Module 03: implement summarize() in labs/03-latency/stats.py")


def histogram(samples: Sequence[float], edges: Sequence[float]) -> list[int]:
    """Count samples per bucket. Bucket i holds edges[i-1] < x <= edges[i]; the last bucket holds x > edges[-1].

    With edges [10, 100] the buckets are: <=10, (10, 100], >100. The result has len(edges) + 1 counts.
    """
    raise NotImplementedError("Module 03: implement histogram() in labs/03-latency/stats.py")
