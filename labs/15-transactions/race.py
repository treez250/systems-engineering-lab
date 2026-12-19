#!/usr/bin/env python3
"""Twenty requests spend one tenant's credits at the same moment. Count what went wrong.

Usage:  python3 labs/15-transactions/race.py                 # naive, atomic and optimistic
        python3 labs/15-transactions/race.py --way naive
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import credits  # noqa: E402

START, PRICE, THREADS, TRIES = 1000, 10, 20, 25   # 500 attempts at 10 credits; only 100 can succeed


def run(way: str) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "credits.db"
        credits.setup(path, "acme", START)
        spend = getattr(credits, f"spend_{way}")
        results, errors, missing = [], [], []

        def worker() -> None:
            conn = credits.connect(path)
            for _ in range(TRIES):
                try:
                    results.append(spend(conn, "acme", PRICE))
                except NotImplementedError as exc:
                    missing.append(exc)
                    break
                except Exception as exc:  # noqa: BLE001 - count it, keep going
                    errors.append(type(exc).__name__)
            conn.close()

        threads = [threading.Thread(target=worker) for _ in range(THREADS)]
        t0 = time.perf_counter()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if missing:
            raise missing[0]
        conn = credits.connect(path)
        final = credits.balance(conn, "acme")
        conn.close()
        ok = sum(results)
        return {"way": way, "spent": ok, "final": final, "free": ok * PRICE - (START - final),
                "errors": len(errors), "ms": (time.perf_counter() - t0) * 1000}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--way", choices=["naive", "atomic", "optimistic"])
    args = parser.parse_args()
    print(f"{THREADS} requests x {TRIES} tries to spend {PRICE} credits from a balance of {START}. At most {START // PRICE} can succeed.\n")
    print(f"{'way':12}{'spends ok':>10}{'final balance':>15}{'free credits':>14}{'errors':>8}{'ms':>8}")
    for way in [args.way] if args.way else ["naive", "atomic", "optimistic"]:
        try:
            r = run(way)
        except NotImplementedError as exc:
            print(f"{way:12}  not written yet ({exc})")
            continue
        print(f"{r['way']:12}{r['spent']:>10}{r['final']:>15}{r['free']:>14}{r['errors']:>8}{r['ms']:>8.0f}")
    print("\nfree credits = credits handed out that the balance never paid for. Must be 0.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
