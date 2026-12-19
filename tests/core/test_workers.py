"""The dialer and the webhook worker do their jobs on the starter code."""

import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from callhub.notifications.signing import sign, verify
from tests.support import LabServer


def wait_for(predicate, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    return predicate()


class Receiver:
    def __init__(self):
        self.received = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                outer.received.append((self.headers, body))
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/hooks"

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class WorkerTest(unittest.TestCase):
    def test_dialer_moves_queued_calls_to_ringing(self):
        with LabServer(workers=True) as lab:
            session = lab.call("POST", "/v1/call-sessions", {"destination": "+15551234567"}).body
            ringing = wait_for(lambda: lab.call("GET", f"/v1/call-sessions/{session['id']}").body["status"] == "ringing")
            self.assertTrue(ringing, "the dialer should hand the call to the carrier within a few seconds")
            fetched = lab.call("GET", f"/v1/call-sessions/{session['id']}").body
            self.assertTrue(fetched["provider_call_id"].startswith("sim_"))

    def test_webhooks_are_delivered_and_signed(self):
        receiver = Receiver()
        try:
            with LabServer(workers=True) as lab:
                endpoint = lab.call("POST", "/v1/webhook-endpoint", {"url": receiver.url}).body
                lab.call("POST", "/v1/call-sessions", {"destination": "queue:hooks"})
                self.assertTrue(wait_for(lambda: len(receiver.received) >= 2), "expected created and ringing events")
                headers, body = receiver.received[0]
                self.assertTrue(verify(endpoint["secret"], headers["CallHub-Signature"], body))
                self.assertEqual(json.loads(body)["type"], "call_session.created")
                self.assertEqual(headers["CallHub-Event-Id"], json.loads(body)["id"])
        finally:
            receiver.close()

    def test_webhook_url_must_be_http(self):
        with LabServer() as lab:
            result = lab.call("POST", "/v1/webhook-endpoint", {"url": "ftp://example.com"})
            self.assertEqual((result.status, result.error_code), (400, "url_invalid"))


class SigningTest(unittest.TestCase):
    def test_round_trip_and_tampering(self):
        header = sign("whsec_test", 1_700_000_000, b'{"a":1}')
        self.assertTrue(verify("whsec_test", header, b'{"a":1}', now=1_700_000_010))
        self.assertFalse(verify("whsec_test", header, b'{"a":2}', now=1_700_000_010))
        self.assertFalse(verify("whsec_other", header, b'{"a":1}', now=1_700_000_010))
        self.assertFalse(verify("whsec_test", header, b'{"a":1}', now=1_700_001_000), "old signatures are rejected")
        self.assertFalse(verify("whsec_test", "garbage", b"{}"))


if __name__ == "__main__":
    unittest.main()
