#!/usr/bin/env python3
"""Run the module 12 scenarios with your traversal.py and print what happened.

Usage:
  python3 labs/12-mesh/simulate.py                       # every pair of NAT kinds
  python3 labs/12-mesh/simulate.py --scenario roaming    # a laptop moves to a cafe mid-call
  python3 labs/12-mesh/simulate.py --scenario outage     # the coordination server goes down
  python3 labs/12-mesh/simulate.py --pair easy open      # one pair; kinds: none, easy, hard, open, loose
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sim  # noqa: E402

PAIRS = [("none", "none"), ("none", "easy"), ("none", "hard"), ("easy", "easy"), ("easy", "hard"), ("hard", "hard")]


def load_traversal():
    spec = importlib.util.spec_from_file_location("traversal", HERE / "traversal.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Traversal


def show_pair(traversal, a: str, b: str, same_lan: bool = False) -> None:
    result = sim.run_pair(traversal, a, b, same_lan=same_lan)
    ab, ba = result["a->b"], result["b->a"]
    label = "same home network" if same_lan else f"{a} <-> {b}"
    worst = min(ab["delivered_after_warmup"], ba["delivered_after_warmup"])
    path = "FAILS" if worst < 0.5 else ("relay" if ab["route"] == "relay" else "direct")
    first = "-" if ab["first_ms"] != ab["first_ms"] else f"{ab['first_ms']:.0f}"
    direct = "-" if ab["first_direct_ms"] != ab["first_direct_ms"] else f"{ab['first_direct_ms']:.0f}"
    delivered = worst * 100
    latency = "-" if ab["latency_ms"] is None else f"{ab['latency_ms']:.1f}"
    print(f"{label:22}{path:9}{delivered:>11.1f}%{first:>12}{direct:>12}{latency:>12}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", choices=["matrix", "roaming", "outage"], default="matrix")
    parser.add_argument("--pair", nargs=2, metavar=("A", "B"))
    args = parser.parse_args()
    traversal = load_traversal()

    if args.scenario == "roaming":
        r = sim.run_roaming(traversal)
        print("a (Rochester) moves from home to a cafe network at 5.0 s, mid-call with b (London).")
        for key in ("a->b", "b->a"):
            v = r[key]
            back = "never" if v["direct_again_after_ms"] is None else f"{v['direct_again_after_ms'] / 1000:.1f} s later"
            print(f"  {key}: {v['lost']} packets lost ({v['lost'] * sim.SEND_EVERY_MS / 1000:.1f} s of audio); direct again: {back}")
        return 0
    if args.scenario == "outage":
        r = sim.run_outage(traversal)
        print("a and b connect; the coordination server goes down at 3.0 s; c tries to join at 4.0 s.")
        print(f"  a->b after the outage: {r['a->b after outage']['delivered']} packets delivered, route {r['a->b after outage']['route']}")
        print(f"  c->a: {r['c->a']['delivered']} packets delivered; c learned about a: {r['c->a']['knows_a']}")
        return 0

    print(f"a in Rochester, b in London. 50 packets a second each way for 10 s.\n")
    print(f"{'NATs':22}{'path':9}{'delivered':>12}{'first ms':>12}{'direct ms':>12}{'one-way ms':>12}")
    pairs = [tuple(args.pair)] if args.pair else PAIRS
    for a, b in pairs:
        show_pair(traversal, a, b)
    if not args.pair:
        show_pair(traversal, "easy", "easy", same_lan=True)
    print("\ndelivered = share of packets sent after 2 s that arrived, worse direction of the two.")
    print("first ms = first packet to arrive; direct ms = first packet on a direct path; one-way = recent median.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
