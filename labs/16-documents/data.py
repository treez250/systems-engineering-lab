"""Synthetic tenants and calls for module 16, shaped as documents. Provided."""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

QUEUES = ["support", "billing", "sales", "general"]
FEATURES = ["recording", "translation", "transcription", "voicemail", "ivr"]
START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def tenants(n: int = 30, seed: int = 16) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for i in range(1, n + 1):
        doc = {"_id": f"tenant-{i:03d}", "name": f"Tenant {i}", "plan": rng.choice(["starter", "team", "enterprise"]),
               "settings": {"features": sorted(rng.sample(FEATURES, rng.randint(1, 4))),
                            "business_hours": {"tz": rng.choice(["America/New_York", "Europe/London"]), "open": "09:00", "close": "17:00"}}}
        if doc["plan"] == "enterprise":          # some documents have fields others do not: that is normal here
            doc["settings"]["sso"] = {"provider": "entra", "domain": f"tenant{i}.example"}
        out.append(doc)
    return out


def calls(n: int = 20_000, seed: int = 16) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for i in range(1, n + 1):
        created = START + timedelta(seconds=rng.randrange(60 * 86400))
        duration = rng.randrange(5, 1200)
        out.append({"_id": f"cs_{i:07d}", "tenant": f"tenant-{rng.randint(1, 30):03d}", "queue": rng.choice(QUEUES),
                    "status": "completed", "created_at": created, "duration_seconds": duration,
                    "caller": f"+1555{rng.randrange(10**7):07d}",
                    "events": [{"type": "created", "at": created}, {"type": "completed", "at": created + timedelta(seconds=duration)}]})
    return out
