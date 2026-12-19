"""A small CallHub admin API that uses handlers.py. Provided; the flaws are in handlers.py.

POST /login           {"user": "...", "password": "..."}  ->  {"token": "..."}   (429 when rate limited)
GET  /calls?q=text    Authorization: Bearer <token>       ->  the tenant's calls matching text
GET  /recordings/<id> Authorization: Bearer <token>       ->  one recording, or 404
"""

from __future__ import annotations

import importlib.util
import json
import secrets
import sqlite3
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
USERS = [("alice", "tenant-a", "sunflower2026"), ("bob", "tenant-b", "Xq7#mP2v!rT9")]   # demo accounts, local only


def load_handlers(path: Path = HERE / "handlers.py"):
    spec = importlib.util.spec_from_file_location("handlers", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_db(handlers) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.executescript("""
        CREATE TABLE users (name TEXT PRIMARY KEY, tenant TEXT, password_hash TEXT);
        CREATE TABLE calls (id INTEGER PRIMARY KEY, tenant TEXT, note TEXT);
        CREATE TABLE recordings (id INTEGER PRIMARY KEY, tenant TEXT, path TEXT);
    """)
    for name, tenant, password in USERS:
        conn.execute("INSERT INTO users VALUES (?, ?, ?)", (name, tenant, handlers.hash_password(password)))
    for i in range(1, 21):
        tenant = "tenant-a" if i % 2 else "tenant-b"
        conn.execute("INSERT INTO calls VALUES (?, ?, ?)", (i, tenant, f"{tenant} call {i}: customer asked about billing"))
        conn.execute("INSERT INTO recordings VALUES (?, ?, ?)", (i, tenant, f"recordings/{tenant}/{i}.wav"))
    conn.commit()
    return conn


class AdminApp:
    def __init__(self, handlers=None):
        self.h = handlers or load_handlers()
        self.db = build_db(self.h)
        self.secret = secrets.token_bytes(32)
        self.limiter = self.h.RateLimiter()
        self.lock = threading.Lock()

    def handle(self, method: str, path: str, query: dict, headers: dict, body: bytes, ip: str) -> tuple[int, dict]:
        if method == "POST" and path == "/login":
            data = json.loads(body or b"{}")
            if not self.limiter.allow(f"login:{ip}:{data.get('user')}"):
                return 429, {"error": "too many attempts"}
            with self.lock:
                row = self.db.execute("SELECT tenant, password_hash FROM users WHERE name = ?", (data.get("user"),)).fetchone()
            if row is None or not self.h.verify_password(str(data.get("password", "")), row[1]):
                return 401, {"error": "wrong user or password"}
            return 200, {"token": self.h.make_token(data["user"], row[0], self.secret)}
        auth = headers.get("authorization", "")
        claims = self.h.verify_token(auth.removeprefix("Bearer "), self.secret) if auth.startswith("Bearer ") else None
        if claims is None:
            return 401, {"error": "sign in"}
        with self.lock:
            if method == "GET" and path == "/calls":
                try:
                    return 200, {"data": self.h.search_calls(self.db, claims["tenant"], query.get("q", ""))}
                except sqlite3.Error:
                    return 400, {"error": "bad search"}
            if method == "GET" and path.startswith("/recordings/") and path.split("/")[-1].isdigit():
                found = self.h.get_recording(self.db, claims["tenant"], int(path.split("/")[-1]))
                return (200, found) if found else (404, {"error": "not found"})
        return 404, {"error": "no such route"}


def serve(app: AdminApp, port: int = 0) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _do(self):
            parts = urlsplit(self.path)
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            status, payload = app.handle(self.command, parts.path, {k: v[0] for k, v in parse_qs(parts.query).items()},
                                         {k.lower(): v for k, v in self.headers.items()}, body, self.client_address[0])
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = _do

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    srv = serve(AdminApp(), 8085)
    print("admin API on http://127.0.0.1:8085  (Ctrl-C to stop)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        sys.exit(0)
