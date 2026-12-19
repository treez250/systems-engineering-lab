"""Module 08 acceptance checks: expand, dual write, backfill under live traffic, verify, switch reads."""

import importlib.util
import json
import random
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tests.support import ROOT, LabServer

spec = importlib.util.spec_from_file_location("lab08_backfill", ROOT / "labs" / "08-migration" / "backfill.py")
backfill = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = backfill
spec.loader.exec_module(backfill)

SAMPLES = ["queue:sales", "+15551234567", "sip:alice@pbx.example", "queue:a-b-c", "+442071234567", "sip:x.y@z.example"]


def add_history(db_path: Path, rows: int, seed: int = 1) -> None:
    """Old-style rows, written before the migration: no new columns filled."""
    rng = random.Random(seed)
    conn = sqlite3.connect(db_path, isolation_level=None)
    conn.execute("BEGIN")
    for i in range(rows):
        ts = "2026-01-01T00:00:00.000Z"
        conn.execute("INSERT INTO call_sessions (id, tenant_id, destination, routed_queue, status, metadata, created_at, updated_at) "
                     "VALUES (?, 'demo-company', ?, 'general', 'completed', '{}', ?, ?)",
                     (f"cs_000000000000{seed:02d}{i:08d}", rng.choice(SAMPLES), ts, ts))
    conn.execute("COMMIT")
    conn.close()


class ParseTest(unittest.TestCase):
    def test_round_trip(self):
        expected = {"queue:sales": ("queue", "sales"), "+15551234567": ("phone", "+15551234567"),
                    "sip:alice@pbx.example": ("sip", "alice@pbx.example")}
        for raw, parts in expected.items():
            self.assertEqual(backfill.parse_destination(raw), parts)
            self.assertEqual(backfill.compose_destination(*parts), raw)
        with self.assertRaises(ValueError):
            backfill.parse_destination("tel:5551234")


class ExpandAndDualWriteTest(unittest.TestCase):
    def test_new_columns_are_nullable(self):
        with LabServer() as lab:
            columns = {r[1]: r for r in lab.query("PRAGMA table_info(call_sessions)")}
            for name in ("destination_type", "destination_value"):
                self.assertIn(name, columns, f"add {name} in a new migration file")
                self.assertEqual(columns[name][3], 0, f"{name} must allow NULL while old rows have no value")

    def test_dual_write_fills_both_shapes(self):
        with LabServer(dest_write_mode="both") as lab:
            session = lab.call("POST", "/v1/call-sessions", {"destination": "sip:bob@pbx.example"}).body
            row = lab.query("SELECT destination, destination_type, destination_value FROM call_sessions WHERE id = ?", (session["id"],))[0]
            self.assertEqual(tuple(row), ("sip:bob@pbx.example", "sip", "bob@pbx.example"))

    def test_reading_from_the_new_columns_returns_the_same_answers(self):
        with LabServer(dest_write_mode="both", dest_read_mode="new") as lab:
            for destination in SAMPLES:
                created = lab.call("POST", "/v1/call-sessions", {"destination": destination}).body
                fetched = lab.call("GET", f"/v1/call-sessions/{created['id']}").body
                self.assertEqual(fetched["destination"], destination)


class BackfillTest(unittest.TestCase):
    def test_backfill_while_the_app_keeps_writing(self):
        with LabServer(dest_write_mode="both") as lab:
            add_history(lab.app.settings.db_path, 6000)
            stop, latencies, statuses = threading.Event(), [], []

            def writer():
                while not stop.is_set():
                    started = time.perf_counter()
                    try:
                        result = lab.call("POST", "/v1/call-sessions", {"destination": random.choice(SAMPLES)})
                    except OSError:
                        return
                    latencies.append((time.perf_counter() - started) * 1000)
                    statuses.append(result.status)

            thread = threading.Thread(target=writer)
            thread.start()
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    summary = backfill.run(lab.app.settings.db_path, 300, 0.01, Path(tmp) / "checkpoint.json")
                time.sleep(0.2)
            finally:
                stop.set()
                thread.join()

            self.assertEqual(summary["updated"], 6000, "every historical row, and only those, needs the backfill")
            self.assertTrue(statuses and all(s == 201 for s in statuses), "live writes must keep succeeding")
            self.assertLess(max(latencies), 1000, "batches must be short: a writer should never wait a second")
            conn = backfill.connect(lab.app.settings.db_path)
            result = backfill.verify(conn)
            conn.close()
            self.assertEqual(result["rows"], 6000 + len(statuses))
            self.assertTrue(result["ok"], result)

    def test_backfill_resumes_after_a_crash_and_reruns_safely(self):
        with LabServer() as lab:
            add_history(lab.app.settings.db_path, 3000)
            with tempfile.TemporaryDirectory() as tmp:
                checkpoint = Path(tmp) / "checkpoint.json"
                first = backfill.run(lab.app.settings.db_path, 500, 0, checkpoint, max_batches=3)  # "crashes" here
                self.assertEqual(first["updated"], 1500)
                self.assertTrue(checkpoint.exists(), "save progress after every batch")
                second = backfill.run(lab.app.settings.db_path, 500, 0, checkpoint)
                self.assertEqual(second["updated"], 1500, "resume where it stopped")
                checkpoint.unlink()
                third = backfill.run(lab.app.settings.db_path, 500, 0, checkpoint)
                self.assertEqual(third["updated"], 0, "a re-run from the start changes nothing")
            conn = backfill.connect(lab.app.settings.db_path)
            self.assertTrue(backfill.verify(conn)["ok"])
            conn.close()

    def test_verify_catches_a_wrong_value(self):
        with LabServer() as lab:
            add_history(lab.app.settings.db_path, 100)
            with tempfile.TemporaryDirectory() as tmp:
                backfill.run(lab.app.settings.db_path, 50, 0, Path(tmp) / "c.json")
            conn = backfill.connect(lab.app.settings.db_path)
            conn.execute("UPDATE call_sessions SET destination_value = 'wrong' WHERE rowid = (SELECT MIN(rowid) FROM call_sessions)")
            conn.execute("UPDATE call_sessions SET destination_type = NULL WHERE rowid = (SELECT MAX(rowid) FROM call_sessions)")
            result = backfill.verify(conn)
            conn.close()
            self.assertEqual((result["missing"], result["mismatched"], result["ok"]), (1, 1, False))


class ChecksumChallengeTest(unittest.TestCase):
    def test_one_bad_row_flags_exactly_one_chunk(self):
        with LabServer() as lab:
            add_history(lab.app.settings.db_path, 2500)
            with tempfile.TemporaryDirectory() as tmp:
                backfill.run(lab.app.settings.db_path, 500, 0, Path(tmp) / "c.json")
            conn = backfill.connect(lab.app.settings.db_path)
            clean = backfill.chunk_checksums(conn, 500)
            self.assertEqual(len(clean), 5)
            self.assertTrue(all(c["old"] == c["new"] for c in clean))
            target = conn.execute("SELECT rowid FROM call_sessions ORDER BY rowid LIMIT 1 OFFSET 1234").fetchone()[0]
            conn.execute("UPDATE call_sessions SET destination_value = destination_value || 'x' WHERE rowid = ?", (target,))
            bad = [c for c in backfill.chunk_checksums(conn, 500) if c["old"] != c["new"]]
            conn.close()
            self.assertEqual(len(bad), 1)
            self.assertTrue(bad[0]["first_rowid"] <= target <= bad[0]["last_rowid"])


if __name__ == "__main__":
    unittest.main()
