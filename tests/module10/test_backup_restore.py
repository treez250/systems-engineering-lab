"""Module 10 acceptance checks: consistent backups under load, restores that prove themselves."""

import ast
import json
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tests.support import ROOT, LabServer

sys.path.insert(0, str(ROOT / "tools"))
import backup as backup_mod  # noqa: E402
import restore as restore_mod  # noqa: E402


class BackupRestoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.lab = LabServer().__enter__()
        for _ in range(300):
            self.lab.call("POST", "/v1/call-sessions", {"destination": "queue:backup"})

    def tearDown(self):
        self.lab.__exit__(None, None, None)
        import shutil
        shutil.rmtree(self.tmp)

    def make_backup(self):
        return backup_mod.backup(self.lab.app.settings.db_path, self.tmp / "backups")

    def test_manifest_describes_the_snapshot(self):
        manifest_path = self.make_backup()
        manifest = json.loads(manifest_path.read_text())
        snapshot = manifest_path.parent / manifest["file"]
        self.assertTrue(snapshot.exists())
        self.assertEqual(manifest["sha256"], backup_mod.sha256_of(snapshot))
        self.assertEqual(manifest["bytes"], snapshot.stat().st_size)
        self.assertEqual(manifest["row_counts"]["call_sessions"], 300)
        self.assertIn("0001_init", manifest["schema_versions"])
        self.assertEqual(list(self.tmp.joinpath("backups").glob("*.partial")), [], "no half-written files left behind")

    def test_backup_under_live_writes_is_consistent(self):
        stop = threading.Event()

        def writer():
            while not stop.is_set():
                try:
                    self.lab.call("POST", "/v1/call-sessions", {"destination": "+15551234567"})
                except OSError:
                    return

        thread = threading.Thread(target=writer)
        thread.start()
        try:
            time.sleep(0.2)
            manifest_path = self.make_backup()
        finally:
            stop.set()
            thread.join()
        manifest = json.loads(manifest_path.read_text())
        conn = sqlite3.connect(manifest_path.parent / manifest["file"])
        self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(backup_mod.row_counts(conn), manifest["row_counts"])
        events = conn.execute("SELECT COUNT(*) FROM events WHERE type = 'call_session.created'").fetchone()[0]
        conn.close()
        self.assertEqual(events, manifest["row_counts"]["call_sessions"],
                         "every call has its created event: the snapshot is one instant, not a mix")

    def test_round_trip(self):
        manifest_path = self.make_backup()
        target = self.tmp / "restored" / "callhub.db"
        report = restore_mod.restore(manifest_path, target)
        self.assertEqual(Path(report["target"]), target)
        original = sorted(tuple(r) for r in self.lab.query("SELECT id, destination FROM call_sessions"))
        conn = sqlite3.connect(target)
        restored = sorted(conn.execute("SELECT id, destination FROM call_sessions").fetchall())
        conn.close()
        self.assertEqual(original, restored)

    def test_a_damaged_backup_is_refused(self):
        manifest_path = self.make_backup()
        snapshot = manifest_path.parent / json.loads(manifest_path.read_text())["file"]
        data = bytearray(snapshot.read_bytes())
        data[len(data) // 2] ^= 0xFF
        snapshot.write_bytes(bytes(data))
        with self.assertRaises(restore_mod.RestoreError) as caught:
            restore_mod.restore(manifest_path, self.tmp / "out.db")
        self.assertIn("checksum", str(caught.exception))
        self.assertFalse((self.tmp / "out.db").exists())

    def test_never_overwrite_by_accident_and_no_stale_wal(self):
        manifest_path = self.make_backup()
        target = self.tmp / "existing.db"
        target.write_text("precious")
        with self.assertRaises(restore_mod.RestoreError):
            restore_mod.restore(manifest_path, target)
        self.assertEqual(target.read_text(), "precious")
        Path(str(target) + "-wal").write_text("stale log from the old database")
        restore_mod.restore(manifest_path, target, force=True)
        self.assertFalse(Path(str(target) + "-wal").exists(), "a stale -wal file would be replayed onto the restore")
        conn = sqlite3.connect(target)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM call_sessions").fetchone()[0], 300)
        conn.close()

    def test_prune_keeps_the_newest(self):
        paths = []
        for _ in range(4):
            paths.append(self.make_backup())
            time.sleep(0.01)
        deleted = backup_mod.prune(self.tmp / "backups", keep=2)
        self.assertEqual(len(deleted), 4, "two backups, two files each")
        remaining = sorted(p.name for p in (self.tmp / "backups").iterdir())
        self.assertEqual(remaining, sorted([paths[2].name, paths[3].name,
                                            json.loads(paths[2].read_text())["file"], json.loads(paths[3].read_text())["file"]]))


class DependencyBudgetTest(unittest.TestCase):
    def test_callhub_uses_only_the_standard_library(self):
        allowed = set(sys.stdlib_module_names) | {"callhub"}
        outside = set()
        for path in (ROOT / "apps" / "callhub" / "callhub").rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module]
                else:
                    continue
                outside |= {n.split(".")[0] for n in names} - allowed
        self.assertEqual(outside, set(), "each third-party dependency needs a written reason in docs/operations.md first")


class FreshnessChallengeTest(unittest.TestCase):
    def test_age_of_the_newest_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertIsNone(backup_mod.newest_backup_age_hours(folder))
            for stamp, created in (("20260101T000000000Z", "2026-01-01T00:00:00Z"), ("20260102T060000000Z", "2026-01-02T06:00:00Z")):
                (folder / f"callhub-{stamp}.manifest.json").write_text(json.dumps({"created_at": created, "file": "x"}))
            now = 1767355200.0  # 2026-01-02T12:00:00Z
            self.assertAlmostEqual(backup_mod.newest_backup_age_hours(folder, now), 6.0)


if __name__ == "__main__":
    unittest.main()
