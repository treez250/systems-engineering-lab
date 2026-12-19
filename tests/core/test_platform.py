"""Migrations and routing reloads."""

import json
import tempfile
import time
import unittest
from pathlib import Path

from callhub.platform.db import Database
from callhub.routing.rules import RoutingTable


class MigrationTest(unittest.TestCase):
    def test_migrate_is_repeatable(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "x.db")
            first = db.migrate()
            self.assertIn("0001_init", first)
            self.assertEqual(db.migrate(), [])
            with db.read() as conn:
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertTrue({"tenants", "call_sessions", "idempotency_keys", "events", "webhook_deliveries", "usage_records"} <= tables)


class RoutingTest(unittest.TestCase):
    def test_reload_on_change_and_keep_last_good_on_bad_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "routing.json"
            path.write_text(json.dumps({"version": 1, "rules": [{"name": "a", "pattern": "^\\+1", "queue": "na"}]}))
            table = RoutingTable(path, check_seconds=0)
            self.assertEqual(table.route("+15551234567"), "na")
            time.sleep(0.01)
            path.write_text(json.dumps({"version": 2, "rules": [{"name": "a", "pattern": "^\\+1", "queue": "north-america"}]}))
            future = time.time() + 5
            import os
            os.utime(path, (future, future))
            self.assertEqual(table.route("+15551234567"), "north-america")
            path.write_text("{broken")
            os.utime(path, (future + 5, future + 5))
            self.assertEqual(table.route("+15551234567"), "north-america")
            self.assertIn("JSONDecodeError", table.last_error)


class IdTest(unittest.TestCase):
    def test_ids_made_in_the_same_millisecond_still_sort_in_order(self):
        from callhub.platform.ids import new_id
        ids = [new_id("cs") for _ in range(5000)]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(len(ids[0]), len("cs_") + 22)


if __name__ == "__main__":
    unittest.main()
