#!/usr/bin/env python3
"""Release a good v2 and a broken v2 with your canary(), and compare with a big-bang deploy.

Usage:  python3 labs/19-deploys/experiment.py
"""

from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rollout  # noqa: E402
import traffic as traffic_mod  # noqa: E402


def release(v2_error_rate: float) -> dict:
    t = traffic_mod.Traffic(v2_error_rate)
    try:
        with contextlib.redirect_stderr(io.StringIO()):   # the broken version logs its injected failures
            result = rollout.canary(t)
        result["steps"] = t.history
        return result
    finally:
        t.close()


def main() -> int:
    print(f"{'release':36}{'result':14}{'requests':>10}{'customer errors':>17}  weights over time")
    for label, rate in (("v2 healthy", 0.0), ("v2 broken (30% of requests fail)", 0.3)):
        r = release(rate)
        steps = " -> ".join(f"{w['v2']}%" for w in r["steps"])
        print(f"{label:36}{r['result']:14}{r['requests']:>10}{r['customer_errors']:>17}  v2 at {steps}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
