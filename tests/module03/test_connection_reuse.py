"""Module 03 guided-lab check: CallHub stops opening a database connection per request."""

import concurrent.futures
import unittest

from tests.support import LabServer


class ConnectionReuseTest(unittest.TestCase):
    def test_one_hundred_requests_do_not_open_one_hundred_connections(self):
        with LabServer() as lab:
            before = lab.app.db.connections_opened
            for _ in range(100):
                lab.call("GET", "/healthz", key=None)
            opened = lab.app.db.connections_opened - before
            self.assertLessEqual(opened, 8, f"100 requests opened {opened} connections; reuse them")

    def test_reuse_is_still_correct_under_concurrency(self):
        with LabServer() as lab:
            with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
                results = list(pool.map(lambda i: lab.call("POST", "/v1/call-sessions", {"destination": "queue:pool"}), range(64)))
            self.assertTrue(all(r.status == 201 for r in results))
            self.assertEqual(lab.query("SELECT COUNT(*) FROM call_sessions")[0][0], 64)

    def test_a_failed_transaction_does_not_leak_into_the_next_one(self):
        with LabServer() as lab:
            db = lab.app.db
            with self.assertRaises(RuntimeError):
                with db.transaction() as conn:
                    conn.execute("INSERT INTO tenants (id, name, api_key_hash, created_at) VALUES ('x', 'x', 'x', 'x')")
                    raise RuntimeError("boom")
            with db.read() as conn:
                self.assertFalse(conn.in_transaction)
                self.assertIsNone(conn.execute("SELECT id FROM tenants WHERE id = 'x'").fetchone())


if __name__ == "__main__":
    unittest.main()
