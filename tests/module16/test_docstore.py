"""Module 16 acceptance checks, against a real MongoDB (local Docker, Atlas or Azure Cosmos DB for MongoDB).

Needs: ./lab venv (installs pymongo) and a reachable MongoDB at MONGODB_URI. Otherwise skipped.
"""

import importlib.util
import os
import sys
import time
import unittest
from datetime import datetime, timedelta, timezone

from tests.support import ROOT

LAB = ROOT / "labs" / "16-documents"
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))
import data  # noqa: E402

try:
    import pymongo
    _client = pymongo.MongoClient(os.environ.get("MONGODB_URI", "mongodb://127.0.0.1:27018"), serverSelectionTimeoutMS=3000)
    _client.admin.command("ping")
    WHY = None
except ImportError:
    WHY = "pymongo not installed: run ./lab venv"
except Exception as exc:  # noqa: BLE001
    WHY = f"MongoDB not reachable ({type(exc).__name__}): start labs/16-documents/docker-compose.yml or set MONGODB_URI"

spec = importlib.util.spec_from_file_location("lab16_docstore", LAB / "docstore.py")
store = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = store
if WHY is None:
    spec.loader.exec_module(store)


def stages(explain):
    plan, out = explain["queryPlanner"]["winningPlan"], []
    plan = plan.get("queryPlan", plan)
    while plan:
        out.append(plan.get("stage"))
        plan = plan.get("inputStage")
    return out


@unittest.skipIf(WHY, WHY or "")
class DocStoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = _client["callhub_test16"]
        _client.drop_database("callhub_test16")
        cls.db.tenants.insert_many(data.tenants())
        cls.calls = data.calls(4000)
        store.setup_validation(cls.db)
        cls.db.calls.insert_many(cls.calls)
        store.create_indexes(cls.db)

    @classmethod
    def tearDownClass(cls):
        _client.drop_database("callhub_test16")

    def test_validator_rejects_bad_documents(self):
        with self.assertRaises(pymongo.errors.WriteError):
            self.db.calls.insert_one({"tenant": "t", "queue": "q", "status": "exploded", "created_at": data.START})
        with self.assertRaises(pymongo.errors.WriteError):
            self.db.calls.insert_one({"tenant": "t", "queue": "q", "status": "queued"})   # no created_at

    def test_recent_calls_use_the_index(self):
        got = store.recent_calls(self.db, "tenant-007", 10)
        expected = sorted((c for c in self.calls if c["tenant"] == "tenant-007"), key=lambda c: c["created_at"], reverse=True)[:10]
        self.assertEqual([c["_id"] for c in got], [c["_id"] for c in expected])
        explain = self.db.calls.find({"tenant": "tenant-007"}).sort("created_at", -1).limit(10).explain()
        self.assertIn("IXSCAN", stages(explain))
        self.assertNotIn("COLLSCAN", stages(explain))

    def test_nested_query(self):
        expected = sorted(t["_id"] for t in data.tenants() if "translation" in t["settings"]["features"])
        self.assertEqual(store.tenants_with_feature(self.db, "translation"), expected)

    def test_aggregation(self):
        start, end = data.START, data.START + timedelta(days=31)
        expected = {}
        for c in self.calls:
            if c["tenant"] == "tenant-007" and start <= c["created_at"] < end:
                expected[c["queue"]] = expected.get(c["queue"], 0) + c["duration_seconds"]
        self.assertEqual(store.minutes_by_queue(self.db, "tenant-007", start, end),
                         {q: round(s / 60, 3) for q, s in expected.items()})

    def test_bounded_event_array(self):
        for i in range(60):
            store.add_event(self.db, "cs_0000001", {"type": "dtmf", "digit": str(i % 10), "n": i}, keep=50)
        events = self.db.calls.find_one({"_id": "cs_0000001"})["events"]
        self.assertEqual(len(events), 50)
        self.assertEqual(events[-1]["n"], 59, "keep the newest")

    def test_sessions_expire_by_themselves(self):
        info = self.db.sessions.index_information()
        ttl = [v for v in info.values() if "expireAfterSeconds" in v]
        self.assertTrue(ttl and ttl[0]["key"][0][0] == "expires_at", "a TTL index on expires_at")


@unittest.skipIf(WHY, WHY or "")
class BucketChallengeTest(unittest.TestCase):
    def test_one_document_per_minute(self):
        db = _client["callhub_test16b"]
        _client.drop_database("callhub_test16b")
        try:
            for second in range(150):
                store.record_sample(db, "cs_x", second, float(second % 7))
            self.assertEqual(db.samples.count_documents({"call_id": "cs_x"}), 3, "150 seconds = 3 minute buckets")
            averages = store.average_jitter_by_minute(db, "cs_x")
            self.assertEqual(sorted(averages), [0, 1, 2])
            self.assertAlmostEqual(averages[0], round(sum(s % 7 for s in range(60)) / 60, 3))
        finally:
            _client.drop_database("callhub_test16b")


if __name__ == "__main__":
    unittest.main()
