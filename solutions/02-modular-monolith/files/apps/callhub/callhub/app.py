"""The composition root: build the app, wire the modules, start the workers.

This is the one file allowed to import every module. Everything else follows
the boundary rules in architecture.json.
"""

from __future__ import annotations

import json
import sys
import threading
import time
import traceback

from .analytics import public as analytics
from .billing import public as billing
from .calls import public as calls
from .notifications import public as notifications
from .platform import clock, faults, idempotency, lifecycle
from .platform.config import Settings
from .platform.db import Database
from .platform.events import EventBus
from .platform.http import ApiError, Request, Response, Router, internal_error, make_server
from .platform.metrics import Metrics
from .routing.public import RoutingTable
from .tenants import public as tenants


class App:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.db = Database(settings.db_path)
        self.db.migrate()
        self.router = Router()
        self.metrics = Metrics()
        self.events = EventBus()
        self.routing = RoutingTable(settings.routing_path)
        self.provider = calls.make_provider(settings.provider_url)
        self._log_lock = threading.Lock()
        self._log_file = None
        if settings.log_path:
            settings.log_path.parent.mkdir(parents=True, exist_ok=True)
            self._log_file = open(settings.log_path, "a", buffering=1)
        self.workers: list = []
        self.draining = False                 # set when the platform asks us to stop (module 19)
        self._in_flight = 0
        self._in_flight_lock = threading.Lock()

        self.router.add("GET", "/healthz", self.health)
        self.router.add("GET", "/metrics", self.metrics_endpoint)
        if settings.debug_endpoints:
            self.router.add("GET", "/debug/threads", self.thread_dump)
            self.router.add("GET", "/debug/sleep", self.debug_sleep)
        calls.configure(settings)
        tenants.register_routes(self)
        calls.register_routes(self)
        notifications.register_routes(self)
        billing.register_routes(self)
        analytics.register_routes(self)

    # request handling -------------------------------------------------
    def in_flight(self) -> int:
        with self._in_flight_lock:
            return self._in_flight

    def dispatch(self, request: Request) -> Response:
        with self._in_flight_lock:
            self._in_flight += 1
        try:
            return self._dispatch(request)
        finally:
            with self._in_flight_lock:
                self._in_flight -= 1

    def _dispatch(self, request: Request) -> Response:
        try:
            handler = self.router.match(request)
            if request.path.startswith("/v1/"):
                with self.db.read() as conn:
                    request.tenant = tenants.authenticate(conn, request)
                if faults.should_fail_request(self.settings.fault_rate):
                    raise faults.InjectedFault("injected request failure (CALLHUB_FAULT_RATE)")
            return handler(request)
        except ApiError as exc:
            return Response(exc.status, exc.to_body(request.request_id), exc.headers)
        except Exception as exc:
            return internal_error(request, exc)

    def observe(self, request: Request, response: Response, latency_ms: float) -> None:
        self.metrics.observe_request(request.route, response.status, latency_ms)
        if self._log_file is None:
            return
        error = response.body.get("error", {}) if isinstance(response.body, dict) else {}
        line = {
            "ts": clock.iso(),
            "request_id": request.request_id,
            "method": request.method,
            "path": request.path,
            "route": request.route,
            "status": response.status,
            "latency_ms": round(latency_ms, 2),
            "tenant": request.tenant.id if request.tenant else None,
            "replayed": response.headers.get("Idempotent-Replayed") == "true",
            "error_code": error.get("code"),
        }
        with self._log_lock:
            self._log_file.write(json.dumps(line) + "\n")

    # operational endpoints --------------------------------------------
    def health(self, request: Request) -> Response:
        if self.draining:   # tell the load balancer to stop sending traffic here
            return Response(503, {"status": "draining"})
        with self.db.read() as conn:
            conn.execute("SELECT 1").fetchone()
        return Response(200, {
            "status": "ok",
            "routing_version": self.routing.active.version,
            "routing_error": self.routing.last_error,
            "provider": self.provider.name,
            "workers": [w.name for w in self.workers if w.is_alive()],
        })

    def metrics_endpoint(self, request: Request) -> Response:
        return Response(200, self.metrics.snapshot())

    def debug_sleep(self, request: Request) -> Response:
        """A deliberately slow request, for module 19's shutdown test. Local labs only."""
        ms = min(int(request.query.get("ms", "1000")), 10_000)
        time.sleep(ms / 1000)
        return Response(200, {"slept_ms": ms})

    def thread_dump(self, request: Request) -> Response:
        """Show what every thread is doing right now. Module 07 uses this to diagnose a hang."""
        names = {t.ident: t.name for t in threading.enumerate()}
        parts = []
        for ident, frame in sys._current_frames().items():
            parts.append(f"--- thread {names.get(ident, ident)} ---\n" + "".join(traceback.format_stack(frame)))
        return Response(200, "\n".join(parts))

    # lifecycle --------------------------------------------------------
    def start_workers(self) -> None:
        self.workers = [
            calls.DialerWorker(self),
            notifications.DeliveryWorker(self.db, self.metrics, lease_seconds=self.settings.webhook_lease_seconds),
            _Maintenance(self),
        ]
        for worker in self.workers:
            worker.start()

    def stop_workers(self) -> None:
        for worker in self.workers:
            worker.stop()
        for worker in self.workers:
            worker.join(timeout=5)

    def close(self) -> None:
        self.stop_workers()
        if self._log_file:
            self._log_file.close()


class _Maintenance(threading.Thread):
    def __init__(self, app: App, every_seconds: float = 60.0):
        super().__init__(name="maintenance", daemon=True)
        self.app = app
        self.every_seconds = every_seconds
        self.stopping = threading.Event()

    def run(self) -> None:
        while not self.stopping.wait(self.every_seconds):
            try:
                removed = idempotency.sweep_expired(self.app.db)
                self.app.metrics.incr("idempotency_keys_swept", removed)
            except Exception as exc:
                print(f"maintenance error: {exc!r}")

    def stop(self) -> None:
        self.stopping.set()


def serve(settings: Settings) -> None:
    app = App(settings)
    if settings.workers:
        app.start_workers()
    server = make_server(app, settings.host, settings.port)
    host, port = server.server_address[:2]
    print(f"CallHub listening on http://{host}:{port}  (db: {settings.db_path}, provider: {app.provider.name})", flush=True)
    lifecycle.install(server, app)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        app.close()
