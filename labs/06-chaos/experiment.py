#!/usr/bin/env python3
"""Chaos experiments for CallHub.

Each experiment states a hypothesis about steady behavior, breaks one thing on
purpose, measures, and says whether the hypothesis held. CallHub runs as a real
child process, so an experiment can kill it with SIGKILL and start it again.

Usage:
  python3 labs/06-chaos/experiment.py --list
  python3 labs/06-chaos/experiment.py carrier-hangs
  python3 labs/06-chaos/experiment.py all              # about three minutes

Each run writes results/06-chaos/<experiment>.md.
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
import tempfile
import time
import uuid
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT, ROOT / "apps" / "callhub", ROOT / "labs" / "common"):
    sys.path.insert(0, str(extra))

import fake_provider  # noqa: E402
import receiver as receiver_mod  # noqa: E402
from tests.support import ProcessServer  # noqa: E402

LAB_ENV = {
    "CALLHUB_WORKERS": "1",
    "CALLHUB_WEBHOOK_LEASE_SECONDS": "3",       # production: 30 s; short so the lab finishes quickly
    "CALLHUB_WEBHOOK_RETRY_BASE_SECONDS": "1",  # production: 2 s
    "CALLHUB_WEBHOOK_RETRY_CAP_SECONDS": "10",  # production: 1 hour
}


@dataclass
class Report:
    name: str
    hypothesis: str
    broke: str
    observations: list[tuple[str, str]] = field(default_factory=list)
    held: bool = False
    lesson: str = ""

    def note(self, label: str, value) -> None:
        self.observations.append((label, str(value)))
        print(f"    {label}: {value}")

    def markdown(self) -> str:
        rows = "\n".join(f"| {label} | {value} |" for label, value in self.observations)
        return (f"# Chaos experiment: {self.name}\n\n**Hypothesis.** {self.hypothesis}\n\n"
                f"**What we broke.** {self.broke}\n\n| Observation | Value |\n|---|---|\n{rows}\n\n"
                f"**Result.** The hypothesis {'held' if self.held else 'did NOT hold'}.\n\n"
                f"**What it teaches.** {self.lesson}\n")


class Rig:
    """A fake carrier, a webhook receiver and CallHub, wired together on a fresh database."""

    def __init__(self, name: str):
        self.tmp = Path(tempfile.mkdtemp(prefix=f"chaos-{name}-"))
        self.provider_server, self.carrier = fake_provider.start()
        self.receiver_server, self.receiver = receiver_mod.start(db_path=self.tmp / "receiver.db")
        env = {**LAB_ENV, "CALLHUB_PROVIDER_URL": f"http://127.0.0.1:{self.provider_server.server_address[1]}",
               "CALLHUB_LOG_PATH": str(self.tmp / "access.jsonl")}
        self.app = ProcessServer(self.tmp / "callhub.db", env).start()

    def connect_receiver(self) -> None:
        url = f"http://127.0.0.1:{self.receiver_server.server_address[1]}/hooks"
        self.receiver.secret = self.app.call("POST", "/v1/webhook-endpoint", {"url": url}).body["secret"]

    def create(self, count: int, destination: str = "+15551234567") -> tuple[list[str], list[float]]:
        ids, latencies = [], []
        for _ in range(count):
            started = time.perf_counter()
            result = self.app.call("POST", "/v1/call-sessions", {"destination": destination},
                                   headers={"Idempotency-Key": f"chaos-{uuid.uuid4()}"})
            latencies.append((time.perf_counter() - started) * 1000)
            ids.append(result.body["id"])
        return ids, latencies

    def transition(self, session_id: str, to: str) -> None:
        body = {"to": to, "duration_seconds": 60} if to == "completed" else {"to": to}
        self.app.call("POST", f"/v1/call-sessions/{session_id}/transition", body)

    def scalar(self, sql: str):
        conn = sqlite3.connect(self.tmp / "callhub.db", timeout=10)
        try:
            return conn.execute(sql).fetchone()[0]
        finally:
            conn.close()

    def statuses(self) -> Counter:
        conn = sqlite3.connect(self.tmp / "callhub.db", timeout=10)
        try:
            return Counter(dict(conn.execute("SELECT status, COUNT(*) FROM call_sessions GROUP BY status").fetchall()))
        finally:
            conn.close()

    def gauge(self, name: str):
        try:
            return self.app.call("GET", "/metrics", key=None, timeout=5).body["gauges"].get(name)
        except OSError:
            return None

    def close(self) -> None:
        self.app.kill()
        fake_provider.stop(self.provider_server, self.carrier)
        self.receiver_server.shutdown()
        self.receiver_server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)


def wait_until(predicate: Callable[[], bool], timeout: float) -> tuple[bool, float]:
    started = time.time()
    while time.time() - started < timeout:
        if predicate():
            return True, time.time() - started
        time.sleep(0.25)
    return predicate(), time.time() - started


# ---------------------------------------------------------------- experiments

def slow_carrier(rig: Rig) -> Report:
    report = Report("slow-carrier",
                    "API calls stay under 100 ms while the carrier takes 1.5 s to answer, and every call still rings within 30 s.",
                    "The carrier adds 1,500 ms to every answer.")
    rig.carrier.set_faults({"latency_ms": 1500})
    ids, latencies = rig.create(8)
    report.note("slowest POST /v1/call-sessions", f"{max(latencies):.1f} ms")
    peak_queue = 0

    def all_ringing() -> bool:
        nonlocal peak_queue
        peak_queue = max(peak_queue, rig.statuses()["queued"])
        return rig.statuses()["ringing"] == len(ids)

    ok, seconds = wait_until(all_ringing, 30)
    report.note("calls ringing", f"{rig.statuses()['ringing']} of {len(ids)}")
    report.note("time until all rang", f"{seconds:.1f} s")
    report.note("most calls waiting at once", peak_queue)
    report.held = max(latencies) < 100 and ok
    report.lesson = ("The API never waits for the carrier: it writes the call and returns. The dialer does the slow work. "
                     "But one dialer places one call at a time, so throughput is 1 / carrier latency. Look at the queue.")
    return report


def carrier_errors(rig: Rig) -> Report:
    report = Report("carrier-errors", "With half the carrier's answers failing, every call still rings within 20 s and none is placed twice.",
                    "The carrier answers 50% of requests with HTTP 503.")
    rig.carrier.set_faults({"error_rate": 0.5})
    ids, _ = rig.create(20)
    ok, seconds = wait_until(lambda: rig.statuses()["ringing"] == len(ids), 20)
    stats = rig.carrier.stats()
    report.note("calls ringing", f"{rig.statuses()['ringing']} of {len(ids)} after {seconds:.1f} s")
    report.note("carrier requests / injected errors", f"{stats['requests']} / {stats['injected'].get('error', 0)}")
    report.note("calls placed twice", stats["duplicate_references"])
    report.held = ok and stats["duplicate_references"] == 0
    report.lesson = "A clean, fast error is the easy case: try again later. The hard failures are the slow and the ambiguous ones."
    return report


def carrier_hangs(rig: Rig) -> Report:
    report = Report("carrier-hangs", "After the carrier recovers from a hang, every call rings within 20 s.",
                    "For 3 s the carrier accepts connections and never answers. Then it recovers.")
    rig.carrier.set_faults({"mode": "hang"})
    first, _ = rig.create(3)
    time.sleep(3)
    rig.carrier.set_faults({"mode": "normal"})
    healed_at = time.time()
    later, _ = rig.create(5)
    total = len(first) + len(later)
    ok, seconds = wait_until(lambda: rig.statuses()["ringing"] == total, 20)
    tick = rig.gauge("dialer_last_tick")
    report.note("calls ringing 20 s after recovery" if not ok else "time to recover", f"{rig.statuses()['ringing']} of {total}" if not ok else f"{seconds:.1f} s")
    report.note("seconds since the dialer last looped", f"{time.time() - tick:.1f}" if tick else "unknown")
    report.note("carrier requests still hanging", rig.carrier.stats()["injected"].get("hang", 0))
    report.held = ok
    report.lesson = ("A request with no timeout can wait forever. The carrier recovered; the dialer did not, because it is still "
                     "waiting on a connection that will never answer. /metrics shows dialer_last_tick frozen. Every call to a "
                     "dependency needs a timeout. Then retries and a circuit breaker decide what happens next.")
    return report


def lost_responses(rig: Rig) -> Report:
    report = Report("lost-responses", "No call is placed twice, even when 30% of the carrier's answers are lost.",
                    "The carrier places the call, then closes the connection before answering, 30% of the time.")
    rig.carrier.set_faults({"drop_rate": 0.3})
    ids, _ = rig.create(15)
    ok, seconds = wait_until(lambda: rig.statuses()["ringing"] == len(ids), 25)
    stats = rig.carrier.stats()
    report.note("calls ringing", f"{rig.statuses()['ringing']} of {len(ids)} after {seconds:.1f} s")
    report.note("answers lost", stats["injected"].get("drop", 0))
    report.note("calls placed more than once", stats["duplicate_references"])
    report.note("extra calls the carrier placed", stats["extra_calls_placed"])
    report.held = ok and stats["extra_calls_placed"] == 0
    report.lesson = ("When an answer is lost you cannot know whether the call was placed. Retrying is right; retrying without "
                     "an idempotency key rings the customer twice. This is module 01's lesson, seen from the other side.")
    return report


def crash_during_delivery(rig: Rig) -> Report:
    report = Report("crash-during-delivery",
                    "After CallHub is killed mid-delivery, every completed-call event still arrives, and no completed call is counted twice.",
                    "SIGKILL CallHub while a webhook delivery is in flight, then start it again.")
    ids, _ = rig.create(6)
    wait_until(lambda: rig.statuses()["ringing"] == len(ids), 15)
    for session_id in ids:
        rig.transition(session_id, "in_progress")
    rig.connect_receiver()  # from here on, events are delivered
    rig.receiver.slow_ms = 2000
    for session_id in ids:
        rig.transition(session_id, "completed")
    time.sleep(3.0)
    rig.app.kill()
    report.note("killed CallHub after", "3.0 s (one delivery done, one in flight)")
    rig.app.start()
    ok, seconds = wait_until(lambda: rig.scalar("SELECT COUNT(*) FROM webhook_deliveries WHERE status = 'pending'") == 0, 60)
    stats = rig.receiver.stats()
    report.note("events delivered (unique)", f"{stats['unique_events']} of {len(ids)}")
    report.note("deliveries that arrived twice", stats["duplicate_deliveries"])
    report.note("completed calls the customer counted", f"{stats['completed_calls_counted']} (true number: {len(ids)})")
    report.held = ok and stats["unique_events"] == len(ids) and stats["completed_calls_counted"] == len(ids)
    report.lesson = ("Delivery is at-least-once: the in-flight event is sent again after the restart. That is correct and "
                     "unavoidable. Correctness moves to the receiver, which must de-duplicate by event id.")
    return report


def receiver_outage(rig: Rig) -> Report:
    report = Report("receiver-outage",
                    "During a 20 s receiver outage CallHub makes at most 8 attempts per event, and after recovery every event arrives within 30 s.",
                    "The customer's receiver answers 503 to everything for 20 seconds. (Stands in for a 10-minute outage.)")
    rig.connect_receiver()
    rig.receiver.down = True
    ids, _ = rig.create(20)
    wait_until(lambda: rig.statuses()["ringing"] == len(ids), 15)
    events = rig.scalar("SELECT COUNT(*) FROM events")
    time.sleep(20)
    rejected = rig.receiver.stats()["rejected_while_down"]
    rig.receiver.down = False
    healed = time.time()
    ok, seconds = wait_until(lambda: rig.scalar("SELECT COUNT(*) FROM webhook_deliveries WHERE status = 'pending'") == 0, 30)
    after = Counter(int(t) for t in rig.receiver.arrivals if t >= healed)
    dead = rig.scalar("SELECT COUNT(*) FROM webhook_deliveries WHERE status = 'dead'")
    report.note("events waiting", events)
    report.note("attempts while the receiver was down", f"{rejected} ({rejected / max(events, 1):.1f} per event)")
    report.note("busiest second after recovery", f"{max(after.values()) if after else 0} requests")
    report.note("time to deliver everything after recovery", f"{seconds:.1f} s" if ok else "not finished in 30 s")
    report.note("deliveries given up (dead)", dead)
    report.held = ok and rejected / max(events, 1) <= 8 and dead == 0
    report.lesson = ("Retrying every second is a denial-of-service attack on a customer who is already down. Exponential backoff "
                     "spaces attempts out; jitter stops them from arriving in lockstep; a cap keeps recovery prompt.")
    return report


EXPERIMENTS = {
    "slow-carrier": slow_carrier,
    "carrier-errors": carrier_errors,
    "carrier-hangs": carrier_hangs,
    "lost-responses": lost_responses,
    "crash-during-delivery": crash_during_delivery,
    "receiver-outage": receiver_outage,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("experiment", nargs="?", default="all")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()
    if args.list:
        for name, fn in EXPERIMENTS.items():
            print(f"{name:24}")
        return 0
    names = list(EXPERIMENTS) if args.experiment == "all" else [args.experiment]
    out_dir = ROOT / "results" / "06-chaos"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = []
    for name in names:
        print(f"\n== {name}")
        rig = Rig(name)
        try:
            report = EXPERIMENTS[name](rig)
        finally:
            rig.close()
        print(f"  hypothesis {'HELD' if report.held else 'DID NOT HOLD'}: {report.hypothesis}")
        (out_dir / f"{name}.md").write_text(report.markdown())
        summary.append((name, report.held))
    print("\nSummary")
    for name, held in summary:
        print(f"  {name:24} {'held' if held else 'did not hold'}")
    print(f"Reports in {out_dir.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
