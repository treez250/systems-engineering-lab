#!/usr/bin/env python3
"""Monthly cost of running CallHub three ways: cloud, rented dedicated servers, or owned hardware.

MODULE 11 (37signals: leaving the cloud) - you write the five functions marked below.
Tests: ./lab check 11. Every formula is spelled out, so the tests can check your arithmetic.

The point is not the answer for these numbers. It is to see WHICH assumptions move the
answer, and by how much, so a decision memo can say "this holds while X stays below Y".

Usage:
  python3 labs/11-cost/model.py                                   # the example assumptions
  python3 labs/11-cost/model.py --assumptions my-quotes.json
  python3 labs/11-cost/model.py --sweep workload.peak_rps=300,1000,3000,10000
  python3 labs/11-cost/model.py --sweep staffing.owned_ops_fte=0.5,1,1.5,2,3
  python3 labs/11-cost/model.py --sweep availability.sites=1,2
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPTIONS = ("cloud", "dedicated", "owned")


def servers_needed(peak_rps: float, servers_per_100_rps: float, headroom: float, sites: int, spares_ratio: float) -> int:
    """Per site: ceil(peak_rps * (1 + headroom) / 100 * servers_per_100_rps). Times sites.
    Then add ceil(that total * spares_ratio) spare servers. Return the grand total.
    Example: 300 rps, 1 per 100 rps, 30% headroom, 2 sites, 20% spares -> 4 per site, 8, plus 2 spares = 10."""
    raise NotImplementedError("Module 11: implement servers_needed()")


def cloud_monthly(a: dict) -> dict:
    """compute  = avg_rps * compute_per_avg_rps_month   (autoscaling: you pay for average, not peak)
    database = managed_db_month
    storage  = storage_tb * storage_per_tb_month
    egress   = egress_tb_month * egress_per_tb
    labor    = cloud_ops_fte * loaded_cost_per_engineer_month
    With sites >= 2, multiply compute and database by (1 + multi_site_premium).
    Return {"compute", "database", "storage", "egress", "labor", "total"}."""
    raise NotImplementedError("Module 11: implement cloud_monthly()")


def dedicated_monthly(a: dict) -> dict:
    """servers   = servers_needed(peak_rps, dedicated.servers_per_100_rps, headroom, sites, spares_ratio=0)
                (the provider replaces broken hardware, so no spares)
    rent      = servers * server_month
    bandwidth = max(0, egress_tb_month - servers * bandwidth_included_tb_per_server) * extra_tb
    storage   = storage_tb * dedicated.storage_per_tb_month
    labor     = dedicated_ops_fte * loaded_cost_per_engineer_month
    migration = migration.one_time_cost / migration.months_to_amortize
    Return {"servers", "rent", "bandwidth", "storage", "labor", "migration", "total"} (servers is not in total)."""
    raise NotImplementedError("Module 11: implement dedicated_monthly()")


def owned_monthly(a: dict) -> dict:
    """servers   = servers_needed(peak_rps, owned.servers_per_100_rps, headroom, sites, owned.spares_ratio)
    hardware  = servers * server_capex / amortize_months
    colo      = servers * colo_per_server_month          (space, power, cooling)
    bandwidth = egress_tb_month * transit_per_tb
    storage   = storage_tb * storage_capex_per_tb / amortize_months
    labor     = owned_ops_fte * loaded_cost_per_engineer_month
    migration = migration.one_time_cost / migration.months_to_amortize
    Return {"servers", "hardware", "colo", "bandwidth", "storage", "labor", "migration", "total"}."""
    raise NotImplementedError("Module 11: implement owned_monthly()")


def recommend(a: dict) -> tuple[str, dict[str, float]]:
    """Return (cheapest option name, {option: monthly total}) over OPTIONS."""
    raise NotImplementedError("Module 11: implement recommend()")


def breakeven(a: dict, path: str, low: float, high: float, cheaper_then: str, cheaper_before: str) -> float | None:
    """MODULE 11 CHALLENGE. The value of `path` (for example "workload.peak_rps") between low and high
    where `cheaper_then` stops costing more than `cheaper_before`. Use bisection to within 1% of the
    range. Return None if the order does not flip inside the range. Use with_value() for each probe."""
    raise NotImplementedError("Module 11 challenge: implement breakeven()")


# ----------------------------------------------------------------- provided

def load(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def with_value(a: dict, path: str, value: float) -> dict:
    """A copy of the assumptions with one number changed. Changing workload.peak_rps keeps
    the same peak-to-average ratio, so avg_rps moves with it."""
    out = copy.deepcopy(a)
    section, key = path.split(".")
    if path == "workload.peak_rps":
        ratio = a["workload"]["avg_rps"] / a["workload"]["peak_rps"]
        out["workload"]["avg_rps"] = value * ratio
    out[section][key] = value
    return out


def show(a: dict) -> None:
    for name, fn in (("cloud", cloud_monthly), ("dedicated", dedicated_monthly), ("owned", owned_monthly)):
        parts = fn(a)
        detail = ", ".join(f"{k} {v:,.0f}" for k, v in parts.items() if k not in ("total",))
        print(f"{name:10}{parts['total']:>12,.0f} / month   ({detail})")
    choice, _ = recommend(a)
    print(f"cheapest: {choice}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--assumptions", default=str(HERE / "assumptions.example.json"))
    parser.add_argument("--sweep", help="path=v1,v2,... for example workload.peak_rps=300,1000,3000")
    args = parser.parse_args()
    a = load(Path(args.assumptions))
    if not args.sweep:
        show(a)
        return 0
    path, values = args.sweep.split("=")
    print(f"{path:>28}" + "".join(f"{o:>12}" for o in OPTIONS) + "   cheapest")
    for value in [float(v) for v in values.split(",")]:
        choice, totals = recommend(with_value(a, path, value))
        print(f"{value:>28g}" + "".join(f"{totals[o]:>12,.0f}" for o in OPTIONS) + f"   {choice}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
