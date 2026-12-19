#!/usr/bin/env python3
"""Generate the evidence for a past (fictional) incident. Deterministic: same seed, same files.

The data is already in data/. Run this only to rebuild it:
  python3 labs/07-incident/past-incident/generate.py
"""

from __future__ import annotations

import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAY = datetime(2026, 3, 6, tzinfo=timezone.utc)
START, END = DAY.replace(hour=13, minute=30), DAY.replace(hour=15, minute=0)
FREEZE = DAY.replace(hour=14, minute=2, second=17)      # the dialer stops looping
RESTART = DAY.replace(hour=14, minute=29, second=34)    # the dialer loops again
TENANTS = {"acme-health": 9, "brightline-legal": 4, "cobalt-logistics": 5, "delta-dental": 3, "evergreen-schools": 2,
           "fjord-travel": 3, "granite-insurance": 4, "harbor-hotels": 3, "ion-energy": 2, "juniper-retail": 4,
           "kestrel-auto": 2, "lumen-clinics": 5}   # tenant: calls per 10 minutes, on average


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def main(out: Path = HERE / "data", seed: int = 2026) -> None:
    rng = random.Random(seed)
    out.mkdir(parents=True, exist_ok=True)
    calls = []
    for tenant, per10 in TENANTS.items():
        t = START
        while True:
            t += timedelta(seconds=rng.expovariate(per10 / 600))
            if t >= END:
                break
            calls.append([tenant, t])
    calls.sort(key=lambda c: c[1])
    rows, backlog = [], []
    for i, (tenant, created) in enumerate(calls, 1):
        if FREEZE <= created < RESTART:
            backlog.append((i, tenant, created))
            continue
        rang = created + timedelta(seconds=rng.uniform(0.3, 2.5))
        rows.append([f"cs_{i:05d}", tenant, iso(created), iso(rang)])
    # After the restart the dialer drains the backlog oldest first, about 2 calls a second.
    drain = RESTART
    for i, tenant, created in backlog:
        drain += timedelta(seconds=rng.uniform(0.35, 0.6))
        rows.append([f"cs_{i:05d}", tenant, iso(created), iso(drain)])
    rows.sort(key=lambda r: r[0])
    with open(out / "calls.csv", "w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["call_session_id", "tenant", "created_at", "rang_at"])
        writer.writerows(rows)

    with open(out / "metrics.jsonl", "w") as handle:
        t = START
        while t < END:
            stuck = FREEZE <= t < RESTART
            tick = FREEZE if stuck else t - timedelta(seconds=rng.uniform(0, 0.3))
            queued = sum(1 for _, _, c in backlog if c <= t) if stuck else (0 if t > drain else
                     max(0, sum(1 for r in rows if r[2] <= iso(t) < r[3])))
            handle.write(json.dumps({"ts": iso(t), "calls_queued": queued, "dialer_last_tick": iso(tick),
                                     "api_p99_ms": round(rng.uniform(6, 11), 1), "api_5xx": 0}) + "\n")
            t += timedelta(seconds=30)

    (out / "deploys.log").write_text(
        "2026-03-06T11:40:12Z deployed callhub 2026.03.06-1 (docs: webhook guide typo)\n"
        "2026-03-06T13:55:03Z deployed callhub 2026.03.06-2 (billing: new wording on invoice PDF footer)\n"
        "2026-03-06T14:21:05Z rolled back callhub to 2026.03.06-1 (suspected billing deploy)\n")
    (out / "tickets.log").write_text(
        "2026-03-06T14:09:40Z ticket 8812 acme-health: \"Our outbound calls are not ringing since about 2pm\"\n"
        "2026-03-06T14:12:02Z ticket 8813 lumen-clinics: \"Patients say callback never came\"\n"
        "2026-03-06T14:16:55Z ticket 8815 cobalt-logistics: \"API returns 201 but nothing happens\"\n"
        "2026-03-06T14:33:10Z ticket 8812 acme-health: \"Calls are coming through again, thanks\"\n")
    (out / "ops.log").write_text(
        "2026-03-06T14:13:31Z on-call paged manually by support (no alert fired)\n"
        "2026-03-06T14:15:20Z on-call: API dashboards green, p99 under 12 ms, no 5xx\n"
        "2026-03-06T14:21:05Z on-call: rolling back 13:55 billing deploy as precaution\n"
        "2026-03-06T14:26:44Z on-call: rollback made no difference; calls_queued still rising\n"
        "2026-03-06T14:28:58Z on-call: /debug/threads shows dialer blocked in socket read to carrier\n"
        "2026-03-06T14:29:30Z on-call: restarting callhub\n"
        "2026-03-06T14:41:00Z carrier status page: \"Between 14:02 and 14:40 UTC some API connections stopped responding\"\n")
    print(f"wrote {len(rows)} calls and evidence files to {out}")


if __name__ == "__main__":
    main()
