"""Service level indicators, error budgets and burn-rate alerts.

MODULE 05 (Google: SRE) - you write these functions. Tests: ./lab check 05

Vocabulary, with numbers:
  SLI     what fraction of requests were good. 9,990 good of 10,000 = 0.999.
  SLO     the target for the SLI over a window. "99.5% of API requests succeed over 30 days."
  budget  the bad requests you may have. 10,000 requests at 99.5% = 50 bad allowed.
  burn    how fast you spend it. A bad share of 1% against a 0.5% budget burns at 2x.
          At 2x, a 30-day budget is gone in 15 days.

An event is one line of var/logs/access.jsonl, already parsed:
  {"ts": "2026-01-05T10:00:00.123Z", "route": "POST /v1/call-sessions", "status": 201, "latency_ms": 2.4, ...}
"""

from __future__ import annotations

from typing import Iterable


def counts_for_sli(event: dict) -> bool:
    """Only customer API traffic counts: routes under /v1/. Health checks and metrics do not."""
    return " /v1/" in event.get("route", "")


def is_good(event: dict) -> bool:
    """A request is good unless the server failed it (status 500 or higher).

    A 400 is the client's mistake, not an outage. A 429 we chose to send is not counted as bad here;
    say in your SLO document whether you agree.
    """
    return event["status"] < 500


def availability(events: Iterable[dict]) -> tuple[int, int]:
    """Return (good, total) over the events that count for the SLI."""
    raise NotImplementedError("Module 05: implement availability()")


def latency(events: Iterable[dict], threshold_ms: float) -> tuple[int, int]:
    """Return (fast, total): requests that count and finished within threshold_ms, out of those that count."""
    raise NotImplementedError("Module 05: implement latency()")


def error_budget(slo: float, good: int, total: int) -> dict:
    """For example slo=0.995, good=9_960, total=10_000 gives
    {"allowed_bad": 50.0, "bad": 40, "consumed": 0.8, "remaining": 0.2}.
    consumed can go above 1.0 when the budget is overspent; remaining is then negative.
    With total = 0 nothing is consumed.
    """
    raise NotImplementedError("Module 05: implement error_budget()")


def burn_rate(slo: float, good: int, total: int) -> float:
    """How many times faster than "exactly on budget" the window is failing. 0.0 when total is 0."""
    raise NotImplementedError("Module 05: implement burn_rate()")


# Multiwindow, multi-burn-rate alerts (Google SRE Workbook, "Alerting on SLOs").
# A rule fires only when BOTH its long and short window burn faster than the threshold:
# the long window proves it matters, the short window proves it is still happening.
ALERT_RULES = [
    # name, long window (s), short window (s), burn threshold, action
    ("page: fast burn", 3600, 300, 14.4, "page"),       # 2% of a 30-day budget in 1 hour
    ("page: slow burn", 6 * 3600, 1800, 6.0, "page"),   # 5% of a 30-day budget in 6 hours
    ("ticket: steady burn", 3 * 86400, 6 * 3600, 1.0, "ticket"),
]


def firing_alerts(events: list[dict], now: float, slo: float, time_scale: float = 1.0) -> list[str]:
    """Names of the ALERT_RULES that fire at time `now` (epoch seconds).

    Each window covers events with now - window * time_scale < ts <= now.
    time_scale lets a lab compress an hour into a minute: time_scale = 1/60.
    Parse "ts" with callhub.platform.clock.parse_iso, or the helper below.
    """
    raise NotImplementedError("Module 05: implement firing_alerts()")


def delivery_sli(rows: Iterable[dict], threshold_seconds: float, now: float) -> tuple[int, int]:
    """MODULE 05 CHALLENGE: "99% of webhook events are delivered within 60 seconds."

    rows are webhook deliveries: {"created_at": epoch seconds, "delivered_at": epoch seconds or None}.
    Return (on_time, total):
      delivered within threshold_seconds of creation  -> on time, counted
      delivered later                                 -> late, counted
      not delivered and older than threshold_seconds  -> late, counted
      not delivered and still inside its time         -> not counted yet (it may still make it)
    """
    raise NotImplementedError("Module 05 challenge: implement delivery_sli()")


def parse_ts(value: str) -> float:
    from datetime import datetime, timezone
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()
