"""Shared helpers for the tests: start CallHub on a temporary database and call it."""

from __future__ import annotations

import contextlib
import http.client
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "apps" / "callhub"
for path in (str(APP_DIR), str(ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from callhub.__main__ import seed  # noqa: E402
from callhub.app import App  # noqa: E402
from callhub.platform.config import Settings  # noqa: E402
from callhub.platform.http import serve_in_thread  # noqa: E402

DEMO_KEY = "sk_test_demo_company_local_only"
OTHER_KEY = "sk_test_other_company_local_only"


@dataclass
class Result:
    status: int
    body: Any
    headers: dict[str, str] = field(default_factory=dict)

    def header(self, name: str) -> str | None:
        return self.headers.get(name.lower())

    @property
    def error_code(self) -> str | None:
        return (self.body or {}).get("error", {}).get("code") if isinstance(self.body, dict) else None


def call(port: int, method: str, path: str, body: Any = None, key: str | None = DEMO_KEY,
         headers: dict[str, str] | None = None, timeout: float = 30) -> Result:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    payload = json.dumps(body).encode() if body is not None else None
    send = {"Content-Type": "application/json"} if payload is not None else {}
    if key:
        send["Authorization"] = f"Bearer {key}"
    send.update(headers or {})
    try:
        conn.request(method, path, body=payload, headers=send)
        response = conn.getresponse()
        raw = response.read()
        try:
            parsed = json.loads(raw) if raw else None
        except ValueError:
            parsed = raw.decode()
        return Result(response.status, parsed, {k.lower(): v for k, v in response.getheaders()})
    finally:
        conn.close()


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class LabServer:
    """CallHub in a background thread, on a fresh temporary database."""

    def __init__(self, workers: bool = False, **overrides: Any):
        self.workers = workers
        self.overrides = overrides
        self.tmp = Path(tempfile.mkdtemp(prefix="callhub-test-"))

    def __enter__(self) -> "LabServer":
        settings = Settings.from_env(
            env={},
            db_path=self.tmp / "callhub.db",
            log_path=self.tmp / "access.jsonl",
            routing_path=self.overrides.pop("routing_path", ROOT / "config" / "routing.json"),
            port=0,
            workers=self.workers,
            debug_endpoints=True,
            **self.overrides,
        )
        self.app = App(settings)
        with contextlib.redirect_stdout(io.StringIO()):
            seed(self.app.db)
        if self.workers:
            self.app.start_workers()
        self.server, self.thread = serve_in_thread(self.app)
        self.port = self.server.server_address[1]
        return self

    def __exit__(self, *exc: Any) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.app.close()
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, method: str, path: str, body: Any = None, **kwargs: Any) -> Result:
        return call(self.port, method, path, body, **kwargs)

    def query(self, sql: str, args: tuple = ()) -> list:
        with self.app.db.read() as conn:
            return conn.execute(sql, args).fetchall()


class ProcessServer:
    """CallHub as a real child process, so a test can kill it and start it again."""

    def __init__(self, db_path: Path, extra_env: dict[str, str] | None = None):
        self.db_path = Path(db_path)
        self.extra_env = extra_env or {}
        self.port = free_port()
        self.proc: subprocess.Popen | None = None

    def start(self) -> "ProcessServer":
        env = dict(os.environ)
        env.update({
            "PYTHONPATH": os.pathsep.join([str(APP_DIR), str(ROOT)]),
            "CALLHUB_DB_PATH": str(self.db_path),
            "CALLHUB_LOG_PATH": "",
            "CALLHUB_PORT": str(self.port),
            "CALLHUB_WORKERS": "0",
        })
        env.update(self.extra_env)
        subprocess.run([sys.executable, "-m", "callhub", "seed"], env=env, check=True, capture_output=True)
        self.proc = subprocess.Popen([sys.executable, "-m", "callhub", "serve"], env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                if call(self.port, "GET", "/healthz", key=None, timeout=1).status == 200:
                    return self
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("CallHub did not start")

    def kill(self) -> None:
        if self.proc:
            self.proc.kill()
            self.proc.wait(timeout=10)
            self.proc = None

    def call(self, method: str, path: str, body: Any = None, **kwargs: Any) -> Result:
        return call(self.port, method, path, body, **kwargs)
