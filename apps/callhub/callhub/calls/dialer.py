"""Background thread that hands queued calls to the carrier and marks them ringing."""

from __future__ import annotations

import threading

from ..platform import clock
from ..platform.resilience import CircuitBreaker, retry
from . import service, store


class DialerWorker(threading.Thread):
    def __init__(self, app, poll_seconds: float = 0.25, batch: int = 10):
        super().__init__(name="dialer", daemon=True)
        self.app = app
        self.poll_seconds = poll_seconds
        self.batch = batch
        self.breaker = CircuitBreaker()
        self.stopping = threading.Event()

    def run(self) -> None:
        while not self.stopping.is_set():
            self.app.metrics.set_gauge("dialer_last_tick", round(clock.now(), 3))
            try:
                placed = self.tick()
            except Exception as exc:
                self.app.metrics.incr("dialer_errors")
                print(f"dialer error: {exc!r}")
                placed = 0
            if placed == 0:
                self.stopping.wait(self.poll_seconds)

    def stop(self) -> None:
        self.stopping.set()

    def tick(self) -> int:
        with self.app.db.read() as conn:
            rows = store.queued_batch(conn, self.batch)
            self.app.metrics.set_gauge("calls_queued", store.count_by_status(conn, "queued"))
        placed = 0
        provider = self.app.provider
        for row in rows:
            try:
                provider_call_id = self.breaker.call(
                    lambda: retry(lambda: provider.place_call(row["id"], row["destination"]))
                )
            except Exception as exc:
                self.app.metrics.incr("dialer_provider_failures")
                self.app.metrics.set_gauge("dialer_breaker_open", 1 if self.breaker.state == "open" else 0)
                continue  # the call stays queued and is tried again on a later tick
            self.app.metrics.set_gauge("dialer_breaker_open", 0)
            with self.app.db.transaction() as conn:
                current = store.get(conn, row["tenant_id"], row["id"])
                if current is not None and current["status"] == "queued":
                    service.transition(conn, self.app, row["tenant_id"], row["id"], "ringing", provider_call_id=provider_call_id)
                    placed += 1
        return placed
