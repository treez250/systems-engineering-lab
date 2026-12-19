"""Module 01 acceptance checks: idempotent call-session creation.

Each test name states the rule it proves. Read the failure message first.
"""

import concurrent.futures
import dataclasses
import tempfile
import unittest
from pathlib import Path

from callhub.platform import clock
from tests.support import OTHER_KEY, LabServer, ProcessServer

BODY = {"destination": "queue:demo-queue"}


def count(lab, sql, args=()):
    return lab.query(sql, args)[0][0]


class IdempotencyTest(unittest.TestCase):
    def setUp(self):
        self.lab = LabServer().__enter__()

    def tearDown(self):
        self.lab.__exit__(None, None, None)
        clock.reset()

    def post(self, key, body=BODY, api_key=None, **kwargs):
        options = {"headers": {"Idempotency-Key": key}}
        if api_key:
            options["key"] = api_key
        options.update(kwargs)
        return self.lab.call("POST", "/v1/call-sessions", body, **options)

    def test_a_retry_returns_the_first_response_and_creates_nothing_new(self):
        first = self.post("demo-request-001")
        second = self.post("demo-request-001")
        self.assertEqual(first.status, 201)
        self.assertEqual(second.status, 201, "a replay returns the original status code")
        self.assertEqual(second.body, first.body, "a replay returns the original body, byte for byte")
        self.assertEqual(second.header("idempotent-replayed"), "true", "a replay is marked with Idempotent-Replayed: true")
        self.assertEqual(count(self.lab, "SELECT COUNT(*) FROM call_sessions"), 1, "two requests, one key: one call session")

    def test_twenty_simultaneous_requests_with_one_key_create_one_record(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
            results = list(pool.map(lambda _: self.post("race-001"), range(20)))
        self.assertEqual(count(self.lab, "SELECT COUNT(*) FROM call_sessions"), 1,
                         "only one of 20 racing requests may create a call session")
        ids = {r.body["id"] for r in results if r.status in (200, 201)}
        self.assertEqual(len(ids), 1, "every successful response must describe the same call session")
        for result in results:
            self.assertIn(result.status, (201, 409), f"unexpected status {result.status}: {result.body}")
            if result.status == 409:
                self.assertEqual(result.error_code, "idempotency_key_in_use")
                self.assertEqual(result.header("retry-after"), "1")

    def test_reusing_a_key_with_different_parameters_is_rejected(self):
        self.post("demo-request-002")
        changed = self.post("demo-request-002", {"destination": "queue:other"})
        self.assertEqual(changed.status, 400)
        self.assertEqual(changed.body["error"]["type"], "idempotency_error")
        self.assertEqual(changed.error_code, "idempotency_key_reused")
        self.assertEqual(count(self.lab, "SELECT COUNT(*) FROM call_sessions"), 1)

    def test_json_key_order_does_not_count_as_different_parameters(self):
        body_a = {"destination": "queue:sales", "metadata": {"a": "1", "b": "2"}}
        body_b = {"metadata": {"b": "2", "a": "1"}, "destination": "queue:sales"}
        self.assertEqual(self.post("order-001", body_a).status, 201)
        self.assertEqual(self.post("order-001", body_b).header("idempotent-replayed"), "true")

    def test_keys_belong_to_one_tenant(self):
        mine = self.post("shared-key")
        theirs = self.post("shared-key", api_key=OTHER_KEY)
        self.assertEqual((mine.status, theirs.status), (201, 201))
        self.assertNotEqual(mine.body["id"], theirs.body["id"], "another tenant's key must never replay your response")
        self.assertIsNone(theirs.header("idempotent-replayed"))
        self.assertEqual(count(self.lab, "SELECT COUNT(*) FROM call_sessions"), 2)

    def test_a_failed_request_leaves_nothing_behind_and_frees_the_key(self):
        self.lab.app.settings = dataclasses.replace(self.lab.app.settings, fault="create_call_after_insert")
        failed = self.post("fail-001")
        self.assertEqual(failed.status, 500)
        self.assertEqual(count(self.lab, "SELECT COUNT(*) FROM call_sessions"), 0, "no half-created call session may remain")
        self.assertEqual(count(self.lab, "SELECT COUNT(*) FROM events"), 0, "no event may remain for work that did not happen")
        self.lab.app.settings = dataclasses.replace(self.lab.app.settings, fault=None)
        retry = self.post("fail-001")
        self.assertEqual(retry.status, 201, "after a failure, a retry with the same key must be able to run")
        self.assertEqual(count(self.lab, "SELECT COUNT(*) FROM call_sessions"), 1)

    def test_an_abandoned_claim_does_not_lock_the_key_forever(self):
        # Simulate a request that claimed the key and then its process died.
        with self.lab.app.db.transaction() as conn:
            now = clock.now()
            conn.execute(
                "INSERT INTO idempotency_keys (tenant_id, key, request_hash, status, locked_at, created_at, expires_at) "
                "VALUES ('demo-company', 'crashed-001', ?, 'in_progress', ?, ?, ?)",
                (self._fingerprint(), now - 120, now - 120, now + 3600),
            )
        result = self.post("crashed-001")
        self.assertEqual(result.status, 201, "a claim older than the lock timeout must be taken over")

    def test_keys_expire_after_the_retention_period(self):
        first = self.post("expiring-001")
        clock.advance(self.lab.app.settings.idempotency_ttl_seconds + 1)
        later = self.post("expiring-001")
        self.assertEqual(later.status, 201)
        self.assertNotEqual(later.body["id"], first.body["id"], "after expiry the same key starts a new operation")
        self.assertIsNone(later.header("idempotent-replayed"))

    def test_requests_without_a_key_still_work(self):
        self.assertEqual(self.lab.call("POST", "/v1/call-sessions", BODY).status, 201)
        self.assertEqual(self.lab.call("POST", "/v1/call-sessions", BODY).status, 201)
        self.assertEqual(count(self.lab, "SELECT COUNT(*) FROM call_sessions"), 2)

    def test_bad_input_is_rejected_before_a_key_is_used(self):
        bad = self.post("validate-001", {"destination": "nowhere"})
        self.assertEqual(bad.error_code, "destination_invalid")
        good = self.post("validate-001", BODY)
        self.assertEqual(good.status, 201, "a rejected request must not reserve the key")

    def test_an_overlong_key_is_rejected(self):
        self.assertEqual(self.post("x" * 256).error_code, "idempotency_key_invalid")

    def _fingerprint(self):
        from callhub.platform.idempotency import request_fingerprint
        return request_fingerprint("POST", "/v1/call-sessions", BODY, "2026-01-01")


class RestartTest(unittest.TestCase):
    def test_protection_survives_a_process_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = ProcessServer(Path(tmp) / "callhub.db").start()
            try:
                first = server.call("POST", "/v1/call-sessions", BODY, headers={"Idempotency-Key": "restart-001"})
                self.assertEqual(first.status, 201)
                server.kill()
                server.start()
                again = server.call("POST", "/v1/call-sessions", BODY, headers={"Idempotency-Key": "restart-001"})
                self.assertEqual(again.body["id"], first.body["id"],
                                 "keys must live in the database, not in process memory")
                self.assertEqual(again.header("idempotent-replayed"), "true")
            finally:
                server.kill()


if __name__ == "__main__":
    unittest.main()
