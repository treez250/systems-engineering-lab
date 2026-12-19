"""Background thread that sends due webhook deliveries."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request

from ..platform import clock
from ..platform.db import Database
from ..platform.metrics import Metrics
from ..tenants.public import get_tenant
from . import retry, signing, store


class DeliveryWorker(threading.Thread):
    def __init__(self, db: Database, metrics: Metrics, poll_seconds: float = 0.5, batch: int = 20,
                 timeout_seconds: float = 5.0, lease_seconds: float = 30.0):
        super().__init__(name="webhook-delivery", daemon=True)
        self.db = db
        self.metrics = metrics
        self.poll_seconds = poll_seconds
        self.batch = batch
        self.timeout_seconds = timeout_seconds
        self.lease_seconds = lease_seconds
        self.stopping = threading.Event()

    def run(self) -> None:
        while not self.stopping.is_set():
            try:
                sent = self.tick()
            except Exception as exc:  # keep the worker alive; count the failure
                self.metrics.incr("webhook_worker_errors")
                print(f"webhook worker error: {exc!r}")
                sent = 0
            if sent == 0:
                self.stopping.wait(self.poll_seconds)

    def stop(self) -> None:
        self.stopping.set()

    def tick(self) -> int:
        with self.db.transaction() as conn:
            due = store.claim_due(conn, self.batch, self.lease_seconds)
            self.metrics.set_gauge("webhook_pending", store.pending_count(conn))
        for row in due:
            self.deliver(row)
        return len(due)

    def deliver(self, row) -> None:
        with self.db.read() as conn:
            tenant = get_tenant(conn, row["tenant_id"])
        body = row["payload"].encode()
        event_id = json.loads(row["payload"])["id"]
        timestamp = int(clock.now())
        headers = {
            "Content-Type": "application/json",
            "CallHub-Event-Id": event_id,
            "CallHub-Signature": signing.sign(tenant.webhook_secret or "", timestamp, body),
            "User-Agent": "CallHub-Webhooks/0.1",
        }
        status_code: int | None = None
        retry_after: str | None = None
        error = ""
        started = time.perf_counter()
        try:
            request = urllib.request.Request(row["url"], data=body, headers=headers, method="POST")
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                status_code = response.status
        except urllib.error.HTTPError as exc:
            status_code = exc.code
            retry_after = exc.headers.get("Retry-After")
            error = f"HTTP {exc.code}"
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        self.metrics.set_gauge("webhook_last_send_ms", round((time.perf_counter() - started) * 1000, 1))

        attempts = row["attempts"] + 1
        with self.db.transaction() as conn:
            if status_code is not None and 200 <= status_code < 300:
                store.mark_succeeded(conn, row["id"], status_code)
                self.metrics.incr("webhook_delivered")
            elif retry.should_give_up(attempts, status_code):
                store.mark_failed(conn, row["id"], status_code, error, None)
                self.metrics.incr("webhook_dead")
            else:
                delay = retry.next_delay_seconds(attempts, status_code, retry_after)
                store.mark_failed(conn, row["id"], status_code, error, clock.now() + delay)
                self.metrics.incr("webhook_retries")
