#!/usr/bin/env python3
"""A restore drill: back up a live, busy database, restore it elsewhere, prove it, and time it.

Usage:  python3 labs/10-boring-stack/drill.py            (needs your backup.py and restore.py)

It starts CallHub on a temporary database, keeps writing calls during the backup,
restores the backup into a second folder, and writes results/10-restore-drill.md.
"""

from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "apps" / "callhub"), str(ROOT / "tools")]

from backup import backup  # noqa: E402
from restore import restore  # noqa: E402
from tests.support import LabServer  # noqa: E402


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="drill-"))
    try:
        with LabServer() as lab:
            print("1. writing 3,000 calls so there is something to lose")
            for i in range(3000):
                lab.call("POST", "/v1/call-sessions", {"destination": "queue:drill"})
            stop, written = threading.Event(), []

            def keep_writing():
                while not stop.is_set():
                    written.append(lab.call("POST", "/v1/call-sessions", {"destination": "+15551234567"}).status)

            writer = threading.Thread(target=keep_writing)
            writer.start()
            print("2. backing up while new calls keep arriving")
            t0 = time.perf_counter()
            manifest_path = backup(lab.app.settings.db_path, work / "backups")
            backup_seconds = time.perf_counter() - t0
            stop.set()
            writer.join()
            manifest = json.loads(manifest_path.read_text())
            print("3. restoring into a fresh folder, as if the laptop had died")
            t1 = time.perf_counter()
            report = restore(manifest_path, work / "restored" / "callhub.db")
            restore_seconds = time.perf_counter() - t1
            live_total = lab.query("SELECT COUNT(*) FROM call_sessions")[0][0]
        captured = manifest["row_counts"]["call_sessions"]
        text = f"""# Restore drill

| Measure | Value |
|---|---|
| Calls in the database during the backup | {live_total:,} at the end |
| Calls captured in the backup | {captured:,} |
| Calls written after the snapshot instant (not in it) | {live_total - captured:,} |
| Backup size | {manifest['bytes']:,} bytes |
| Backup time | {backup_seconds:.2f} s |
| Restore and verify time | {restore_seconds:.2f} s |
| Checks passed | sha256, integrity_check, row counts for {len(manifest['row_counts'])} tables |

What this proves: a backup taken under live writes restores to a consistent database,
and the restore takes {restore_seconds:.2f} s on this machine for {manifest['bytes'] / 1e6:.1f} MB.

What it does not prove: how long a restore of a much larger database takes, whether the
backup survives losing this disk (it is on the same disk), or that anyone can do this at 3 a.m.
without this script. The calls written during the backup are the recovery point gap: if the
database died right after the backup, those {live_total - captured:,} calls would be lost.
"""
        out = ROOT / "results" / "10-restore-drill.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)
        print(text)
        print(f"saved {out.relative_to(ROOT)}")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
