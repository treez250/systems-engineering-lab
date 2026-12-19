"""When to retry a failed webhook delivery, and when to give up.

REFERENCE SOLUTION for the module 06 challenge.

STARTER VERSION: retry every second, forever. While a receiver is down, CallHub
keeps hammering it. When it comes back, every pending delivery hits it at once.
Module 06 measures the damage.

Target policy:
  * exponential backoff with full jitter: random between 0 and min(CAP, BASE * 2 ** (attempts - 1))
  * honor a Retry-After header given in seconds (still capped at CAP)
  * give up after MAX_ATTEMPTS, or at once on 410 Gone (the receiver says the endpoint is gone)
"""

from __future__ import annotations

import os
import random

BASE_SECONDS = float(os.environ.get("CALLHUB_WEBHOOK_RETRY_BASE_SECONDS", "2"))
CAP_SECONDS = float(os.environ.get("CALLHUB_WEBHOOK_RETRY_CAP_SECONDS", "3600"))
MAX_ATTEMPTS = int(os.environ.get("CALLHUB_WEBHOOK_MAX_ATTEMPTS", "15"))


def next_delay_seconds(attempts: int, status_code: int | None, retry_after: str | None) -> float:
    """Seconds to wait before the next attempt. `attempts` counts tries so far (1 after the first)."""
    if retry_after and retry_after.strip().isdigit():
        return min(CAP_SECONDS, float(retry_after))  # the receiver told us when; believe it, within reason
    return random.random() * min(CAP_SECONDS, BASE_SECONDS * 2 ** (attempts - 1))


def should_give_up(attempts: int, status_code: int | None) -> bool:
    """True when the delivery should stop and be marked dead."""
    return status_code == 410 or attempts >= MAX_ATTEMPTS
