#!/usr/bin/env python3
"""Deploy a routing config, or roll back to the previous one.

Usage:
  python3 labs/07-incident/deploy.py labs/07-incident/configs/v4-partner-sip.json
  python3 labs/07-incident/deploy.py --rollback
  python3 labs/07-incident/deploy.py --history

Every deploy keeps a copy in var/routing-history/, so rollback is one command.
CallHub notices the new file within about a second; no restart needed.
The deploy runs routing/validate.py first, and refuses a config with problems.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "callhub"))
from callhub.routing.validate import problems  # noqa: E402

LIVE = ROOT / "config" / "routing.json"
HISTORY = ROOT / "var" / "routing-history"
LOG = ROOT / "var" / "deploys.log"


def log(message: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with open(LOG, "a") as handle:
        handle.write(f"{stamp} {message}\n")
    print(f"{stamp} {message}")


def deploy(path: Path) -> int:
    raw = json.loads(path.read_text())
    found = problems(raw)
    if found:
        print("Refusing to deploy. Problems:")
        for problem in found:
            print(f"  - {problem}")
        return 1
    HISTORY.mkdir(parents=True, exist_ok=True)
    if LIVE.exists():
        current = json.loads(LIVE.read_text())
        shutil.copyfile(LIVE, HISTORY / f"{int(time.time() * 1000)}-v{current.get('version')}.json")
    tmp = LIVE.with_suffix(".json.tmp")
    shutil.copyfile(path, tmp)
    tmp.replace(LIVE)  # atomic: CallHub never reads a half-written file
    log(f"deployed routing config version {raw.get('version')} from {path}")
    return 0


def rollback() -> int:
    saved = sorted(HISTORY.glob("*.json")) if HISTORY.exists() else []
    if not saved:
        print("Nothing to roll back to.")
        return 1
    previous = saved[-1]
    tmp = LIVE.with_suffix(".json.tmp")
    shutil.copyfile(previous, tmp)
    tmp.replace(LIVE)
    previous.unlink()
    log(f"rolled back routing config to version {json.loads(LIVE.read_text()).get('version')}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("config", nargs="?")
    parser.add_argument("--rollback", action="store_true")
    parser.add_argument("--history", action="store_true")
    args = parser.parse_args()
    if args.history:
        print(LOG.read_text() if LOG.exists() else "No deploys yet.")
        return 0
    if args.rollback:
        return rollback()
    if not args.config:
        parser.error("give a config file, or --rollback")
    return deploy(Path(args.config))


if __name__ == "__main__":
    sys.exit(main())
