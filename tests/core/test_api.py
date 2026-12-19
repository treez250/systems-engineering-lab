"""Core API behavior. These pass on a clean checkout and must keep passing."""

import unittest

from tests.support import OTHER_KEY, LabServer


class CallSessionApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = LabServer().__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.lab.__exit__(None, None, None)

    def create(self, destination="queue:sales", **extra):
        return self.lab.call("POST", "/v1/call-sessions", {"destination": destination, **extra})

    def test_create_returns_the_new_session(self):
        result = self.create(metadata={"crm_id": "42"})
        self.assertEqual(result.status, 201)
        self.assertTrue(result.body["id"].startswith("cs_"))
        self.assertEqual(result.body["object"], "call_session")
        self.assertEqual(result.body["status"], "queued")
        self.assertEqual(result.body["routed_queue"], "direct")
        self.assertEqual(result.body["metadata"], {"crm_id": "42"})
        self.assertTrue(result.header("request-id").startswith("req_"))

    def test_routing_rules_pick_the_queue(self):
        self.assertEqual(self.create("+18005550100").body["routed_queue"], "support")
        self.assertEqual(self.create("+442071234567").body["routed_queue"], "emea")
        self.assertEqual(self.create("+15551234567").body["routed_queue"], "general")

    def test_unknown_parameter_is_rejected_by_name(self):
        result = self.create(tenant_id="other-company")
        self.assertEqual(result.status, 400)
        self.assertEqual(result.body["error"]["code"], "parameter_unknown")
        self.assertEqual(result.body["error"]["param"], "tenant_id")

    def test_missing_and_invalid_destination(self):
        missing = self.lab.call("POST", "/v1/call-sessions", {})
        self.assertEqual((missing.status, missing.error_code), (400, "parameter_missing"))
        bad = self.create("call my mom")
        self.assertEqual((bad.status, bad.error_code), (400, "destination_invalid"))

    def test_invalid_json(self):
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.lab.port)
        conn.request("POST", "/v1/call-sessions", body=b"{nope", headers={"Authorization": "Bearer sk_test_demo_company_local_only"})
        response = conn.getresponse()
        self.assertEqual(response.status, 400)
        self.assertIn(b"invalid_json", response.read())
        conn.close()

    def test_content_length_is_parsed_strictly(self):
        import socket
        for header, status in (("-1", b"400"), ("abc", b"400"), (str(10 ** 9), b"413")):
            with socket.create_connection(("127.0.0.1", self.lab.port), timeout=5) as sock:
                sock.sendall(f"POST /v1/call-sessions HTTP/1.1\r\nHost: x\r\nContent-Length: {header}\r\n\r\n".encode())
                reply = sock.recv(200)
            self.assertIn(status, reply.split(b"\r\n")[0], f"Content-Length: {header}")

    def test_authentication(self):
        self.assertEqual(self.lab.call("GET", "/v1/call-sessions", key=None).error_code, "missing_api_key")
        self.assertEqual(self.lab.call("GET", "/v1/call-sessions", key="sk_wrong").error_code, "invalid_api_key")

    def test_tenants_cannot_see_each_other(self):
        session = self.create().body
        result = self.lab.call("GET", f"/v1/call-sessions/{session['id']}", key=OTHER_KEY)
        self.assertEqual((result.status, result.error_code), (404, "resource_missing"))

    def test_state_machine(self):
        session = self.create().body
        path = f"/v1/call-sessions/{session['id']}/transition"
        self.assertEqual(self.lab.call("POST", path, {"to": "completed"}).error_code, "invalid_transition")
        self.assertEqual(self.lab.call("POST", path, {"to": "ringing"}).status, 200)
        answered = self.lab.call("POST", path, {"to": "in_progress"}).body
        self.assertIsNotNone(answered["answered_at"])
        done = self.lab.call("POST", path, {"to": "completed", "duration_seconds": 42}).body
        self.assertEqual((done["status"], done["duration_seconds"]), ("completed", 42))
        again = self.lab.call("POST", path, {"to": "completed"})
        self.assertEqual((again.status, again.error_code), (409, "invalid_transition"))

    def test_usage_counts_completed_calls(self):
        session = self.create().body
        path = f"/v1/call-sessions/{session['id']}/transition"
        for step in ("ringing", "in_progress"):
            self.lab.call("POST", path, {"to": step})
        self.lab.call("POST", path, {"to": "completed", "duration_seconds": 30})
        usage = self.lab.call("GET", "/v1/usage?from=2000-01-01&to=2100-01-01", key=OTHER_KEY).body
        self.assertEqual(usage["seconds"], 0)
        usage = self.lab.call("GET", "/v1/usage?from=2000-01-01&to=2100-01-01").body
        self.assertGreaterEqual(usage["seconds"], 30)
        self.assertGreaterEqual(usage["calls"], 1)

    def test_list_pages_with_a_cursor(self):
        ids = [self.lab.call("POST", "/v1/call-sessions", {"destination": "queue:paging"}, key=OTHER_KEY).body["id"] for _ in range(5)]
        first = self.lab.call("GET", "/v1/call-sessions?limit=2", key=OTHER_KEY).body
        self.assertTrue(first["has_more"])
        self.assertEqual([s["id"] for s in first["data"]], ids[::-1][:2])
        second = self.lab.call("GET", f"/v1/call-sessions?limit=2&starting_after={first['data'][-1]['id']}", key=OTHER_KEY).body
        self.assertEqual([s["id"] for s in second["data"]], ids[::-1][2:4])
        bad = self.lab.call("GET", "/v1/call-sessions?starting_after=cs_missing", key=OTHER_KEY)
        self.assertEqual((bad.status, bad.error_code), (400, "resource_missing"))
        self.assertEqual(self.lab.call("GET", "/v1/call-sessions?limit=500").error_code, "parameter_invalid_integer")
        self.assertEqual(self.lab.call("GET", "/v1/call-sessions?colour=red").error_code, "parameter_unknown")

    def test_events_are_recorded_with_each_change(self):
        session = self.create("queue:events").body
        events = self.lab.call("GET", "/v1/events?limit=100").body["data"]
        created = [e for e in events if e["data"]["object"]["id"] == session["id"]]
        self.assertEqual([e["type"] for e in created], ["call_session.created"])

    def test_unknown_route_and_method(self):
        self.assertEqual(self.lab.call("GET", "/v1/nothing-here").status, 404)
        self.assertEqual(self.lab.call("DELETE", "/v1/call-sessions").status, 405)

    def test_health_and_metrics(self):
        health = self.lab.call("GET", "/healthz", key=None).body
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["routing_version"], 3)
        metrics = self.lab.call("GET", "/metrics", key=None).body
        self.assertIn("requests", metrics)


if __name__ == "__main__":
    unittest.main()
