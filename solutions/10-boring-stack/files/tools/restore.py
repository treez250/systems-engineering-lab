#!/usr/bin/env python3
"""Restore a CallHub backup, and prove it is complete before anything uses it.

REFERENCE SOLUTION for module 10.

Checks, in order. Stop at the first failure and say which one failed:
  1. the snapshot's sha256 matches its manifest (the file was not damaged or changed)
  2. PRAGMA integrity_check says "ok"
  3. every table's row count matches the manifest
Never overwrite an existing database unless force=True.
Restore to a temporary name first, check it, then move it into place.

Usage:
  python3 tools/restore.py var/backups/callhub-20260105T100000Z.manifest.json --to /tmp/restored.db
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backup import row_counts, sha256_of  # noqa: E402,F401


class RestoreError(RuntimeError):
    pass


def restore(manifest_path: Path, target: Path, force: bool = False) -> dict:
    """Restore the backup described by manifest_path to target. Return {"target", "rows", "seconds"}.
    Raise RestoreError with a clear reason when any check fails."""
    started = time.perf_counter()
    manifest = json.loads(Path(manifest_path).read_text())
    snapshot = Path(manifest_path).parent / manifest["file"]
    if not snapshot.exists():
        raise RestoreError(f"the snapshot {snapshot.name} named in the manifest is missing")
    if sha256_of(snapshot) != manifest["sha256"]:
        raise RestoreError("checksum mismatch: the backup file is damaged or was changed after it was made")
    target = Path(target)
    if target.exists() and not force:
        raise RestoreError(f"{target} already exists; restore elsewhere, or pass force=True to replace it")
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.with_name(target.name + ".restoring")
    shutil.copyfile(snapshot, staging)
    try:
        conn = sqlite3.connect(staging)
        try:
            check = conn.execute("PRAGMA integrity_check").fetchone()[0]
            counts = row_counts(conn)
        finally:
            conn.close()
        if check != "ok":
            raise RestoreError(f"integrity_check failed: {check}")
        if counts != manifest["row_counts"]:
            differ = sorted(t for t in set(counts) | set(manifest["row_counts"]) if counts.get(t) != manifest["row_counts"].get(t))
            raise RestoreError(f"row counts differ from the manifest for: {', '.join(differ)}")
    except BaseException:
        staging.unlink(missing_ok=True)
        raise
    # A leftover -wal file from the old database would be replayed onto the new one. Remove it.
    for suffix in ("-wal", "-shm"):
        Path(str(target) + suffix).unlink(missing_ok=True)
    staging.replace(target)
    return {"target": str(target), "rows": sum(counts.values()), "seconds": time.perf_counter() - started}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest")
    parser.add_argument("--to", required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    try:
        report = restore(Path(args.manifest), Path(args.to), args.force)
    except RestoreError as exc:
        print(f"RESTORE FAILED: {exc}")
        return 1
    print(f"restored {report['rows']:,} rows to {report['target']} in {report['seconds']:.2f} s; all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
