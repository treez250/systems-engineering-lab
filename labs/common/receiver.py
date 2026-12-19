#!/usr/bin/env python3
"""A customer's webhook receiver, for experiments. It checks signatures and records every arrival.

POST /hooks         CallHub sends events here
POST /admin/mode    {"down": true} answers 503; {"slow_ms": 2000} answers slowly; {"down": false, "slow_ms": 0} heals
GET  /stats         arrivals, duplicates, actions run, busiest second

The business logic lives in labs/06-chaos/receiver_logic.py (the module 06 challenge).

Usage:  ./lab receiver --port 8090 --secret whsec_...
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sqlite3
import sys
import tempfile
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "callhub"))
from callhub.notifications.signing import verify  # noqa: E402

spec = importlib.util.spec_from_file_location("receiver_logic", ROOT / "labs" / "06-chaos" / "receiver_logic.py")
logic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(logic)


class Receiver:
    def __init__(self, secret: str | None, db_path: Path):
        self.secret = secret
        self.db_path = db_path
        self.lock = threading.Lock()
        self.down = False
        self.slow_ms = 0
        self.arrivals: list[float] = []
        self.seen: Counter[str] = Counter()
        self.actions = 0
        self.rejected = 0
        self.bad_signatures = 0
        conn = self.connect()
        logic.setup(conn)
        conn.close()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10, isolation_level=None, check_same_thread=False)
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def stats(self) -> dict:
        with self.lock:
            per_second = Counter(int(t) for t in self.arrivals)
            conn = self.connect()
            total = conn.execute("SELECT COALESCE(SUM(completed_calls), 0) FROM monthly_totals").fetchone()[0]
            conn.close()
            return {
                "received": len(self.arrivals),
                "unique_events": len(self.seen),
                "duplicate_deliveries": sum(n - 1 for n in self.seen.values()),
                "actions_run": self.actions,
                "completed_calls_counted": total,
                "rejected_while_down": self.rejected,
                "bad_signatures": self.bad_signatures,
                "busiest_second": max(per_second.values()) if per_second else 0,
                "down": self.down,
                "slow_ms": self.slow_ms,
            }


def make_handler(receiver: Receiver):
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
            self.reply(200, receiver.stats()) if self.path == "/stats" else self.reply(404, {})

        def do_POST(self) -> None:
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if self.path == "/admin/mode":
                changes = json.loads(raw or b"{}")
                with receiver.lock:
                    receiver.down = bool(changes.get("down", receiver.down))
                    receiver.slow_ms = int(changes.get("slow_ms", receiver.slow_ms))
                return self.reply(200, {"down": receiver.down, "slow_ms": receiver.slow_ms})
            if self.path != "/hooks":
                return self.reply(404, {})
            now = time.time()
            with receiver.lock:
                receiver.arrivals.append(now)
                down, slow_ms = receiver.down, receiver.slow_ms
            if down:
                with receiver.lock:
                    receiver.rejected += 1
                return self.reply(503, {"error": "receiver is down"})
            if receiver.secret and not verify(receiver.secret, self.headers.get("CallHub-Signature", ""), raw):
                with receiver.lock:
                    receiver.bad_signatures += 1
                return self.reply(400, {"error": "bad signature"})
            if slow_ms:
                time.sleep(slow_ms / 1000)
            event = json.loads(raw)
            conn = receiver.connect()
            try:
                ran = logic.handle_event(conn, event, now)
            finally:
                conn.close()
            with receiver.lock:
                receiver.seen[event["id"]] += 1
                receiver.actions += 1 if ran else 0
            self.reply(200, {"received": event["id"]})

    return Handler


class QuietServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address) -> None:
        # A client that timed out and hung up is normal in these experiments, not an error.
        import sys
        if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            super().handle_error(request, client_address)


def start(port: int = 0, secret: str | None = None, db_path: Path | None = None):
    db_path = db_path or Path(tempfile.mkdtemp(prefix="receiver-")) / "receiver.db"
    receiver = Receiver(secret, db_path)
    server = QuietServer(("127.0.0.1", port), make_handler(receiver))
    threading.Thread(target=server.serve_forever, name="receiver", daemon=True).start()
    return server, receiver


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--secret", help="the whsec_... value from POST /v1/webhook-endpoint")
    parser.add_argument("--db", default=str(ROOT / "var" / "receiver.db"))
    args = parser.parse_args()
    Path(args.db).parent.mkdir(parents=True, exist_ok=True)
    start(args.port, args.secret, Path(args.db))
    print(f"receiver on http://127.0.0.1:{args.port}/hooks  stats at /stats")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
