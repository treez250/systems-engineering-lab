#!/usr/bin/env python3
"""Restore a CallHub backup, and prove it is complete before anything uses it.

MODULE 10 (Zerodha: a boring stack) - you write restore().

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
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backup import row_counts, sha256_of  # noqa: E402,F401


class RestoreError(RuntimeError):
    pass


def restore(manifest_path: Path, target: Path, force: bool = False) -> dict:
    """Restore the backup described by manifest_path to target. Return {"target", "rows", "seconds"}.
    Raise RestoreError with a clear reason when any check fails."""
    raise NotImplementedError("Module 10: implement restore() in tools/restore.py")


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
