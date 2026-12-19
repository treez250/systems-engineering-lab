"""Fault injection for labs. Never enable these outside a lab.

CALLHUB_FAULT names one failure point, for example `create_call_after_insert`.
CALLHUB_FAULT_RATE makes that share of /v1 requests fail with a 500.
"""

from __future__ import annotations

import random


class InjectedFault(RuntimeError):
    pass


def maybe_fail(active: str | None, point: str) -> None:
    if active == point:
        raise InjectedFault(f"injected fault at {point}")


def should_fail_request(rate: float) -> bool:
    return rate > 0 and random.random() < rate
