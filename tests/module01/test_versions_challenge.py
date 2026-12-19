"""Module 01 challenge checks: API version 2026-09-01 (duration_seconds becomes duration_ms)."""

import unittest

from tests.support import LabServer

NEW = {"CallHub-Version": "2026-09-01"}


class VersionChallengeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = LabServer().__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.lab.__exit__(None, None, None)

    def completed_call(self):
        session = self.lab.call("POST", "/v1/call-sessions", {"destination": "queue:versions"}).body
        path = f"/v1/call-sessions/{session['id']}/transition"
        for step in ("ringing", "in_progress"):
            self.lab.call("POST", path, {"to": step})
        self.lab.call("POST", path, {"to": "completed", "duration_seconds": 7})
        return session["id"]

    def test_old_clients_keep_the_old_shape(self):
        session_id = self.completed_call()
        body = self.lab.call("GET", f"/v1/call-sessions/{session_id}").body
        self.assertEqual(body["duration_seconds"], 7)
        self.assertNotIn("duration_ms", body)

    def test_new_version_uses_milliseconds_everywhere(self):
        session_id = self.completed_call()
        fetched = self.lab.call("GET", f"/v1/call-sessions/{session_id}", headers=NEW).body
        self.assertEqual(fetched["duration_ms"], 7000)
        self.assertNotIn("duration_seconds", fetched)
        listed = self.lab.call("GET", "/v1/call-sessions?limit=1", headers=NEW).body["data"][0]
        self.assertIn("duration_ms", listed)
        created = self.lab.call("POST", "/v1/call-sessions", {"destination": "queue:versions"}, headers=NEW).body
        self.assertIsNone(created["duration_ms"])

    def test_unknown_version_is_a_clear_error(self):
        result = self.lab.call("GET", "/v1/call-sessions", headers={"CallHub-Version": "2025-01-01"})
        self.assertEqual((result.status, result.error_code), (400, "api_version_invalid"))

    def test_same_key_with_another_version_is_a_different_request(self):
        first = self.lab.call("POST", "/v1/call-sessions", {"destination": "queue:v"}, headers={"Idempotency-Key": "ver-001"})
        self.assertEqual(first.status, 201)
        second = self.lab.call("POST", "/v1/call-sessions", {"destination": "queue:v"},
                               headers={"Idempotency-Key": "ver-001", **NEW})
        self.assertEqual(second.error_code, "idempotency_key_reused")


if __name__ == "__main__":
    unittest.main()
