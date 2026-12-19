#!/usr/bin/env python3
"""Send the same create request 20 times at once, with ONE idempotency key. Count what got created.

Usage:  python3 labs/01-api/race.py            (CallHub must be running: ./lab serve)
        python3 labs/01-api/race.py --requests 50 --port 8080
"""

from __future__ import annotations

import argparse
import concurrent.futures
import http.client
import json
import time
import uuid
from collections import Counter

KEY = "sk_test_demo_company_local_only"


def create(port: int, idempotency_key: str, marker: str):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    body = json.dumps({"destination": "queue:demo-queue", "metadata": {"race": marker}})
    conn.request("POST", "/v1/call-sessions", body=body, headers={
        "Authorization": f"Bearer {KEY}", "Content-Type": "application/json", "Idempotency-Key": idempotency_key})
    response = conn.getresponse()
    data = json.loads(response.read())
    replayed = response.getheader("Idempotent-Replayed") == "true"
    conn.close()
    return response.status, data, replayed


def count_created(port: int, marker: str) -> int:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    conn.request("GET", "/v1/call-sessions?limit=100", headers={"Authorization": f"Bearer {KEY}"})
    data = json.loads(conn.getresponse().read())["data"]
    conn.close()
    return sum(1 for s in data if s["metadata"].get("race") == marker)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--requests", type=int, default=20)
    args = parser.parse_args()
    marker = uuid.uuid4().hex[:8]
    key = f"race-{marker}"
    started = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.requests) as pool:
        results = list(pool.map(lambda _: create(args.port, key, marker), range(args.requests)))
    elapsed = (time.perf_counter() - started) * 1000
    outcomes = Counter()
    for status, data, replayed in results:
        if status == 201 and replayed:
            outcomes["201 replayed"] += 1
        elif status == 201:
            outcomes["201 created"] += 1
        else:
            outcomes[f"{status} {data.get('error', {}).get('code', '')}".strip()] += 1
    print(f"{args.requests} requests with Idempotency-Key {key} in {elapsed:.0f} ms")
    for outcome, n in sorted(outcomes.items()):
        print(f"  {outcome:32} {n}")
    created = count_created(args.port, marker)
    print(f"call sessions that now exist for this key: {created}")
    print("SAFE: one operation." if created == 1 else "UNSAFE: a retry created duplicates.")
    return 0 if created == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
