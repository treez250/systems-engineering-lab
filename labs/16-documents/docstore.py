"""CallHub's data as MongoDB documents.

MODULE 16 (document databases) - you write these functions. Tests: ./lab check 16 (needs ./lab venv and MongoDB)

`db` is a pymongo Database. Collections: tenants, calls, sessions, samples (challenge).
Each function's docstring says exactly what the tests check.
"""

from __future__ import annotations

from datetime import datetime


def setup_validation(db) -> None:
    """Create the `calls` collection with a $jsonSchema validator: required fields tenant (string),
    queue (string), status (one of queued, ringing, in_progress, completed, failed, canceled) and
    created_at (date). Drop the collection first if it exists."""
    raise NotImplementedError("Module 16: implement setup_validation()")


def create_indexes(db) -> None:
    """calls: a compound index on (tenant ascending, created_at descending).
    sessions: a TTL index on expires_at, so MongoDB deletes each session when expires_at passes."""
    raise NotImplementedError("Module 16: implement create_indexes()")


def recent_calls(db, tenant: str, limit: int = 20) -> list[dict]:
    """The tenant's newest calls first, at most `limit`. Must use the compound index (no collection scan)."""
    raise NotImplementedError("Module 16: implement recent_calls()")


def tenants_with_feature(db, feature: str) -> list[str]:
    """Ids of tenants whose settings.features list contains feature, sorted."""
    raise NotImplementedError("Module 16: implement tenants_with_feature()")


def minutes_by_queue(db, tenant: str, start: datetime, end: datetime) -> dict[str, float]:
    """With one aggregation pipeline ($match, $group, ...): total minutes per queue for the tenant's
    calls created in [start, end). Round to 3 places."""
    raise NotImplementedError("Module 16: implement minutes_by_queue()")


def add_event(db, call_id: str, event: dict, keep: int = 50) -> None:
    """Append event to the call's events array, keeping only the newest `keep` events ($push with $slice).
    Arrays that grow forever make documents grow forever: MongoDB documents are limited to 16 MB."""
    raise NotImplementedError("Module 16: implement add_event()")


def record_sample(db, call_id: str, second: int, jitter_ms: float) -> None:
    """MODULE 16 CHALLENGE: the bucket pattern. One document per call per minute in `samples`:
    {"call_id", "minute": second // 60, "count", "sum_jitter", "samples": [{"s": second, "jitter": ...}]}.
    Use one update_one with upsert=True, $push and $inc. Never one document per sample."""
    raise NotImplementedError("Module 16 challenge: implement record_sample()")


def average_jitter_by_minute(db, call_id: str) -> dict[int, float]:
    """MODULE 16 CHALLENGE: {minute: average jitter} from the bucket documents (sum_jitter / count), rounded to 3."""
    raise NotImplementedError("Module 16 challenge: implement average_jitter_by_minute()")
