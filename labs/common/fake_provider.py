#!/usr/bin/env python3
"""A fake phone carrier for chaos experiments. It never places real calls.

POST /calls            {"destination": "...", "reference": "<call session id>"}  -> {"id": "prov_..."}
                       Honors Idempotency-Key: the same key returns the same id, and counts as one placement.
POST /admin/faults     change behavior, for example {"latency_ms": 3000} or {"mode": "hang"}
GET  /admin/stats      placements, duplicates, injected faults
POST /admin/reset      clear stats and faults

Fault fields (all optional):
  latency_ms    add this much delay to every answer
  error_rate    share of requests answered with HTTP 503 (0.0 to 1.0)
  drop_rate     share of requests where the call IS placed but the answer is lost (connection closed)
  drop_first    true: lose the answer to the first request for each call, every time (repeatable tests)
  mode          "normal", "hang" (hold every request open without answering) or "down" (refuse with 503)

Usage:  ./lab fake-provider --port 8082
"""

from __future__ import annotations

import argparse
import json
import random
import secrets
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Carrier:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.release = threading.Event()  # wakes requests that are hanging
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.faults = {"latency_ms": 0, "error_rate": 0.0, "drop_rate": 0.0, "drop_first": False, "mode": "normal"}
            self.by_key: dict[str, str] = {}
            self.placements: Counter[str] = Counter()
            self.requests = 0
            self.injected: Counter[str] = Counter()
        self.release.set()
        self.release = threading.Event()

    def set_faults(self, changes: dict) -> dict:
        with self.lock:
            self.faults.update({k: v for k, v in changes.items() if k in self.faults})
            # Healing does NOT free requests that are already hanging. A real stuck
            # connection stays stuck after the far end recovers; only a client
            # timeout gets you out. reset() and stop() free them.
            return dict(self.faults)

    def stats(self) -> dict:
        with self.lock:
            duplicates = {ref: n for ref, n in self.placements.items() if n > 1}
            return {
                "requests": self.requests,
                "placements": sum(self.placements.values()),
                "unique_references": len(self.placements),
                "duplicate_references": len(duplicates),
                "extra_calls_placed": sum(n - 1 for n in duplicates.values()),
                "injected": dict(self.injected),
                "faults": dict(self.faults),
            }


def make_handler(carrier: Carrier):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args) -> None:
            pass

        def reply(self, status: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            if self.path == "/admin/stats":
                self.reply(200, carrier.stats())
            else:
                self.reply(404, {"error": "not found"})

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            if self.path == "/admin/faults":
                return self.reply(200, carrier.set_faults(body))
            if self.path == "/admin/reset":
                carrier.reset()
                return self.reply(200, {"reset": True})
            if self.path != "/calls":
                return self.reply(404, {"error": "not found"})

            with carrier.lock:
                carrier.requests += 1
                faults = dict(carrier.faults)
                release = carrier.release
            if faults["mode"] == "hang":
                carrier.injected["hang"] += 1
                release.wait(timeout=120)  # hold the connection open, answer nothing
            if faults["mode"] == "down":
                carrier.injected["down"] += 1
                return self.reply(503, {"error": "carrier unavailable"})
            if faults["latency_ms"]:
                time.sleep(faults["latency_ms"] / 1000)
            if random.random() < faults["error_rate"]:
                carrier.injected["error"] += 1
                return self.reply(503, {"error": "injected failure"})

            key = self.headers.get("Idempotency-Key")
            reference = body.get("reference", "")
            with carrier.lock:
                first_time = carrier.placements[reference] == 0 and not (key and key in carrier.by_key)
                if key and key in carrier.by_key:
                    call_id = carrier.by_key[key]  # same request again: same answer, no new call
                else:
                    call_id = "prov_" + secrets.token_hex(6)
                    carrier.placements[body.get("reference", call_id)] += 1
                    if key:
                        carrier.by_key[key] = call_id
            if random.random() < faults["drop_rate"] or (faults["drop_first"] and first_time):
                carrier.injected["drop"] += 1
                self.close_connection = True  # the call was placed, but the caller never hears so
                self.connection.close()
                return
            self.reply(201, {"id": call_id, "status": "dialing"})

    return Handler


class QuietServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address) -> None:
        # A client that timed out and hung up is normal in these experiments, not an error.
        import sys
        if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            super().handle_error(request, client_address)


def start(port: int = 0) -> tuple[ThreadingHTTPServer, Carrier]:
    carrier = Carrier()
    server = QuietServer(("127.0.0.1", port), make_handler(carrier))
    threading.Thread(target=server.serve_forever, name="fake-provider", daemon=True).start()
    return server, carrier


def stop(server: ThreadingHTTPServer, carrier: Carrier) -> None:
    carrier.reset()  # frees any hanging request
    server.shutdown()
    server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8082)
    args = parser.parse_args()
    server, _ = start(args.port)
    print(f"fake carrier on http://127.0.0.1:{args.port}  (start CallHub with CALLHUB_PROVIDER_URL=http://127.0.0.1:{args.port})")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
