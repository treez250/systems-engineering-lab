#!/usr/bin/env python3
"""Load the module 16 data into MongoDB and show what your docstore.py does with it.

Usage:  var/venv/bin/python labs/16-documents/explore.py
Connects to MONGODB_URI (default: the local docker-compose MongoDB). Uses the database callhub_lab16.
"""

from __future__ import annotations

import importlib.util
import os
import sys
import time
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import data  # noqa: E402

try:
    import pymongo
except ImportError:
    sys.exit("pymongo is not installed here. Run ./lab venv, then use var/venv/bin/python.")

URI = os.environ.get("MONGODB_URI", "mongodb://127.0.0.1:27018")


def winning_plan_stages(explain: dict) -> list[str]:
    stages, plan = [], explain["queryPlanner"]["winningPlan"]
    plan = plan.get("queryPlan", plan)
    while plan:
        stages.append(plan.get("stage"))
        plan = plan.get("inputStage")
    return stages


def main() -> int:
    spec = importlib.util.spec_from_file_location("docstore", HERE / "docstore.py")
    store = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(store)
    client = pymongo.MongoClient(URI, serverSelectionTimeoutMS=8000)
    db = client["callhub_lab16"]
    print(f"MongoDB {client.server_info()['version']} at {URI.split('@')[-1]}")
    client.drop_database("callhub_lab16")
    db.tenants.insert_many(data.tenants())
    calls = data.calls()
    t0 = time.perf_counter()
    try:
        store.setup_validation(db)
        db.calls.insert_many(calls)
        print(f"loaded {len(calls):,} calls in {time.perf_counter() - t0:.2f} s")
        scan = db.calls.find({"tenant": "tenant-007"}).sort("created_at", -1).limit(20).explain()
        print(f"before indexes, newest calls for one tenant: plan {winning_plan_stages(scan)}, "
              f"documents examined {scan['executionStats']['totalDocsExamined'] if 'executionStats' in scan else 'see explain'}")
        store.create_indexes(db)
        explain = db.calls.find({"tenant": "tenant-007"}).sort("created_at", -1).limit(20).explain()
        print(f"after indexes: plan {winning_plan_stages(explain)}")
        print(f"tenants with translation: {store.tenants_with_feature(db, 'translation')}")
        start = data.START
        print(f"minutes by queue, tenant-007, January: {store.minutes_by_queue(db, 'tenant-007', start, start + timedelta(days=31))}")
        try:
            db.calls.insert_one({"tenant": "tenant-001", "queue": "support", "status": "exploded", "created_at": start})
            print("validator: accepted a call with status 'exploded' (it should not)")
        except pymongo.errors.WriteError:
            print("validator: rejected a call with status 'exploded'")
    except NotImplementedError as exc:
        print(f"docstore.py is not finished yet: {exc}")
    finally:
        client.drop_database("callhub_lab16")
        client.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
