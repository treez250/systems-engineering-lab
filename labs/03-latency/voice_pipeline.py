#!/usr/bin/env python3
"""Simulate the delay a caller hears in a live speech-translation call.

One "turn": the caller stops talking, and the listener hears the translation start.
The stages run one after another, so the turn's delay is their sum.

Every number below is an ASSUMPTION for practice, not a measurement of any
product. Replace them with your own measurements when you have them.

Usage:
  python3 labs/03-latency/voice_pipeline.py                     # compare all scenarios
  python3 labs/03-latency/voice_pipeline.py --scenario baseline --stages
  python3 labs/03-latency/voice_pipeline.py --turns 20000 --seed 7
"""

from __future__ import annotations

import argparse
import math
import random
import sys
from dataclasses import dataclass, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stats import percentile, summarize  # noqa: E402


@dataclass(frozen=True)
class Stage:
    name: str
    median_ms: float
    p95_ms: float       # equal to median_ms means a fixed delay

    def sample(self, rng: random.Random) -> float:
        if self.p95_ms <= self.median_ms:
            return self.median_ms
        # Lognormal: most samples sit near the median, with a long slow tail.
        sigma = (math.log(self.p95_ms) - math.log(self.median_ms)) / 1.645
        return rng.lognormvariate(math.log(self.median_ms), sigma)


BASELINE = [
    Stage("end-of-speech detection (silence wait)", 500, 500),
    Stage("uplink network", 40, 90),
    Stage("speech to text, final result", 150, 400),
    Stage("translation", 120, 350),
    Stage("text to speech, whole sentence", 600, 1100),
    Stage("downlink network", 40, 90),
    Stage("playout jitter buffer", 60, 60),
]


def with_stage(stages: list[Stage], name_start: str, **changes) -> list[Stage]:
    return [replace(s, **changes) if s.name.startswith(name_start) else s for s in stages]


SCENARIOS = {
    "baseline": BASELINE,
    "shorter silence wait (500 to 300 ms)": with_stage(BASELINE, "end-of-speech", median_ms=300, p95_ms=300),
    "faster translation model (half the time)": with_stage(BASELINE, "translation", median_ms=60, p95_ms=175),
    "streaming speech out (first audio, not whole sentence)": with_stage(
        BASELINE, "text to speech", name="text to speech, first audio chunk", median_ms=180, p95_ms=450),
    "closer region (network halves)": with_stage(
        with_stage(BASELINE, "uplink", median_ms=20, p95_ms=45), "downlink", median_ms=20, p95_ms=45),
}


def simulate(stages: list[Stage], turns: int, seed: int) -> tuple[list[float], dict[str, list[float]]]:
    rng = random.Random(seed)
    totals: list[float] = []
    per_stage: dict[str, list[float]] = {s.name: [] for s in stages}
    for _ in range(turns):
        total = 0.0
        for stage in stages:
            value = stage.sample(rng)
            per_stage[stage.name].append(value)
            total += value
        totals.append(total)
    return totals, per_stage


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--turns", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--scenario", choices=sorted(SCENARIOS), default=None)
    parser.add_argument("--stages", action="store_true", help="show each stage of the chosen scenario")
    args = parser.parse_args()

    names = [args.scenario] if args.scenario else list(SCENARIOS)
    print(f"{'scenario':58}{'p50':>9}{'p95':>9}{'p99':>9}   (ms, {args.turns} turns, seed {args.seed})")
    for name in names:
        totals, per_stage = simulate(SCENARIOS[name], args.turns, args.seed)
        s = summarize(totals)
        print(f"{name:58}{s['p50']:>9.0f}{s['p95']:>9.0f}{s['p99']:>9.0f}")
        if args.stages:
            print()
            print(f"  {'stage':54}{'p50':>9}{'p95':>9}")
            for stage_name, values in per_stage.items():
                print(f"  {stage_name:54}{percentile(values, 50):>9.0f}{percentile(values, 95):>9.0f}")
            stage_p95_sum = sum(percentile(v, 95) for v in per_stage.values())
            print(f"\n  sum of the stage p95s: {stage_p95_sum:.0f} ms   real p95 of the whole turn: {s['p95']:.0f} ms")
            print("  The two differ because slow stages rarely line up in the same turn.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
