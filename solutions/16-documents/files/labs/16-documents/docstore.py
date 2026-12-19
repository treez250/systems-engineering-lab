"""CallHub's data as MongoDB documents.

REFERENCE SOLUTION for module 16. Explanation: modules/16-documents/solution.md
"""

from __future__ import annotations

from datetime import datetime

from pymongo import ASCENDING, DESCENDING

STATUSES = ["queued", "ringing", "in_progress", "completed", "failed", "canceled"]


def setup_validation(db) -> None:
    db.drop_collection("calls")
    db.create_collection("calls", validator={"$jsonSchema": {
        "bsonType": "object",
        "required": ["tenant", "queue", "status", "created_at"],
        "properties": {
            "tenant": {"bsonType": "string"},
            "queue": {"bsonType": "string"},
            "status": {"enum": STATUSES},
            "created_at": {"bsonType": "date"},
        },
    }})


def create_indexes(db) -> None:
    db.calls.create_index([("tenant", ASCENDING), ("created_at", DESCENDING)], name="tenant_created")
    db.sessions.create_index("expires_at", expireAfterSeconds=0, name="sessions_ttl")


def recent_calls(db, tenant: str, limit: int = 20) -> list[dict]:
    return list(db.calls.find({"tenant": tenant}).sort("created_at", DESCENDING).limit(limit))


def tenants_with_feature(db, feature: str) -> list[str]:
    return sorted(doc["_id"] for doc in db.tenants.find({"settings.features": feature}, {"_id": 1}))


def minutes_by_queue(db, tenant: str, start: datetime, end: datetime) -> dict[str, float]:
    pipeline = [
        {"$match": {"tenant": tenant, "created_at": {"$gte": start, "$lt": end}}},
        {"$group": {"_id": "$queue", "seconds": {"$sum": "$duration_seconds"}}},
        {"$project": {"minutes": {"$divide": ["$seconds", 60]}}},
    ]
    return {row["_id"]: round(row["minutes"], 3) for row in db.calls.aggregate(pipeline)}


def add_event(db, call_id: str, event: dict, keep: int = 50) -> None:
    db.calls.update_one({"_id": call_id}, {"$push": {"events": {"$each": [event], "$slice": -keep}}})


def record_sample(db, call_id: str, second: int, jitter_ms: float) -> None:
    db.samples.update_one(
        {"call_id": call_id, "minute": second // 60},
        {"$push": {"samples": {"s": second, "jitter": jitter_ms}}, "$inc": {"count": 1, "sum_jitter": jitter_ms}},
        upsert=True,
    )


def average_jitter_by_minute(db, call_id: str) -> dict[int, float]:
    return {doc["minute"]: round(doc["sum_jitter"] / doc["count"], 3)
            for doc in db.samples.find({"call_id": call_id}, {"minute": 1, "count": 1, "sum_jitter": 1})}
