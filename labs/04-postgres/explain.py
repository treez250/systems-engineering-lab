#!/usr/bin/env python3
"""Run every query in queries.sql with EXPLAIN (ANALYZE, BUFFERS) and summarize the plans.

Usage:
  python3 labs/04-postgres/explain.py --label before     # saves results/04-postgres/before/Q*.txt
  python3 labs/04-postgres/explain.py --label after
  python3 labs/04-postgres/explain.py --query Q2          # one query, full plan printed
  python3 labs/04-postgres/explain.py --file labs/04-postgres/keyset.sql
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import pg  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", help="save plans under results/04-postgres/<label>/")
    parser.add_argument("--query", help="only this query, for example Q2")
    parser.add_argument("--file", help="explain the single query in this file instead")
    parser.add_argument("--runs", type=int, default=3, help="run each query this many times and keep the fastest")
    args = parser.parse_args()

    ok, why = pg.available()
    if not ok:
        print(f"Cannot reach the lab database: {why}\nSee the module 04 lab, stage 1.")
        return 1

    if args.file:
        text = "\n".join(l for l in Path(args.file).read_text().splitlines() if not l.startswith("--"))
        selected = {"file": text.strip().rstrip(";")}
    else:
        selected = pg.queries()
        if args.query:
            selected = {args.query: selected[args.query]}

    out_dir = ROOT / "results" / "04-postgres" / args.label if args.label else None
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)

    print(f"{'query':7}{'ms':>10}{'pages':>9}  plan")
    for name, sql in selected.items():
        best = None
        for _ in range(max(1, args.runs)):  # the first run may read from disk; later runs show the warm cost
            result = pg.explain_json(sql)
            if best is None or result["Execution Time"] < best["Execution Time"]:
                best = result
        plan = best["Plan"]
        print(f"{name:7}{best['Execution Time']:>10.2f}{pg.buffers(plan):>9}  {pg.describe(plan)}")
        if out_dir or args.query or args.file:
            text = pg.explain_text(sql)
            if out_dir:
                (out_dir / f"{name}.txt").write_text(f"{sql};\n\n{text}\n")
            if args.query or args.file:
                print("\n" + text + "\n")
    if out_dir:
        print(f"\nSaved full plans to {out_dir.relative_to(ROOT)}/")
    print("\npages = 8 KB buffer pages touched (shared hit + read). Fewer pages, less work.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
