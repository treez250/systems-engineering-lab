#!/usr/bin/env python3
"""Back up CallHub's database while it keeps running.

REFERENCE SOLUTION for module 10. Explanation: modules/10-boring-stack/solution.md

A backup you cannot restore is not a backup. This file makes the copy; tools/restore.py
proves it works. Copying callhub.db with `cp` while CallHub writes can capture a
half-written state. SQLite's online backup API copies a consistent snapshot.

Each backup is two files in the destination folder:
  callhub-<UTC time>.db             the snapshot
  callhub-<UTC time>.manifest.json  {"file", "sha256", "bytes", "created_at", "schema_versions", "row_counts"}

Usage:
  python3 tools/backup.py                    # var/callhub.db -> var/backups/
  python3 tools/backup.py --keep 7           # and delete all but the 7 newest
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "var" / "callhub.db"
DEFAULT_DEST = ROOT / "var" / "backups"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def row_counts(conn: sqlite3.Connection) -> dict[str, int]:
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    return {table: conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] for table in tables}


def backup(db_path: Path, dest_dir: Path) -> Path:
    """Write a consistent snapshot and its manifest. Return the manifest's path."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    now = time.time()
    base = "callhub-" + time.strftime("%Y%m%dT%H%M%S", time.gmtime(now)) + f"{int(now * 1000) % 1000:03d}Z"
    snapshot = dest_dir / f"{base}.db"
    partial = dest_dir / f"{base}.db.partial"
    source = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=30)
    target = sqlite3.connect(partial)
    try:
        source.backup(target)  # one step: every page from the same instant
        target.execute("PRAGMA journal_mode = DELETE")  # one self-contained file, no -wal beside it
        counts = row_counts(target)
        versions = [r[0] for r in target.execute("SELECT version FROM schema_migrations ORDER BY version")]
    finally:
        target.close()
        source.close()
    partial.replace(snapshot)  # a half-written backup never has the final name
    manifest = {
        "file": snapshot.name,
        "sha256": sha256_of(snapshot),
        "bytes": snapshot.stat().st_size,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
        "schema_versions": versions,
        "row_counts": counts,
    }
    manifest_path = dest_dir / f"{base}.manifest.json"
    tmp = manifest_path.with_suffix(".json.partial")
    tmp.write_text(json.dumps(manifest, indent=2))
    tmp.replace(manifest_path)
    return manifest_path


def prune(dest_dir: Path, keep: int) -> list[Path]:
    """Delete all but the `keep` newest backups (snapshot and manifest together). Return what was deleted."""
    manifests = sorted(dest_dir.glob("callhub-*.manifest.json"))  # the timestamp in the name sorts by age
    deleted = []
    for manifest in manifests[:-keep] if keep > 0 else []:
        snapshot = dest_dir / json.loads(manifest.read_text())["file"]
        for path in (snapshot, manifest):
            if path.exists():
                path.unlink()
                deleted.append(path)
    return deleted


def newest_backup_age_hours(dest_dir: Path, now: float | None = None) -> float | None:
    """MODULE 10 CHALLENGE: hours since the newest manifest's created_at, or None if there is none.
    Monitoring calls this; an alert fires when it is older than the promised recovery point."""
    from datetime import datetime, timezone

    manifests = sorted(dest_dir.glob("callhub-*.manifest.json")) if dest_dir.exists() else []
    if not manifests:
        return None
    created = json.loads(manifests[-1].read_text())["created_at"]
    stamp = datetime.strptime(created, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
    return ((time.time() if now is None else now) - stamp) / 3600


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=str(DEFAULT_DB))
    parser.add_argument("--dest", default=str(DEFAULT_DEST))
    parser.add_argument("--keep", type=int, default=0, help="delete all but this many newest backups (0 keeps all)")
    args = parser.parse_args()
    started = time.perf_counter()
    manifest_path = backup(Path(args.db), Path(args.dest))
    manifest = json.loads(manifest_path.read_text())
    print(f"backup {manifest['file']}: {manifest['bytes']:,} bytes, sha256 {manifest['sha256'][:12]}..., "
          f"{sum(manifest['row_counts'].values()):,} rows, {time.perf_counter() - started:.2f} s")
    if args.keep:
        for path in prune(Path(args.dest), args.keep):
            print(f"deleted old backup {path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
