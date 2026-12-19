#!/usr/bin/env python3
"""Play 60 seconds of a call over four networks with different jitter buffers, and score each.

Usage:  python3 labs/20-voice/experiment.py
        python3 labs/20-voice/experiment.py --profile "mobile 4G"
"""

from __future__ import annotations

import argparse
import importlib.util
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import network  # noqa: E402

SECONDS = 60
FIXED = [40, 80, 120, 200]


def load_jitter():
    spec = importlib.util.spec_from_file_location("jitter", HERE / "jitter.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def play_call(buffer, arrivals, seconds: float = SECONDS) -> dict:
    """Feed arrivals and playout ticks to the buffer in time order. Returns quality numbers."""
    frames = int(seconds * 1000 / network.PTIME_MS)
    i, delays = 0, []
    for k in range(frames):
        delay = getattr(buffer, "current_delay_ms", getattr(buffer, "delay_ms", 0))
        now = k * network.PTIME_MS + delay
        while i < len(arrivals) and arrivals[i][0] <= now:
            buffer.push(arrivals[i][1], arrivals[i][0])
            i += 1
        buffer.play(now)
        delays.append(getattr(buffer, "current_delay_ms", getattr(buffer, "delay_ms", 0)))
    stats = buffer.stats
    total = stats["played"] + stats["concealed"]
    missing = stats["concealed"] / total if total else 1.0
    mouth_to_ear = statistics.mean(delays) + network.PTIME_MS          # + packetization (one frame)
    return {"missing": missing, "late": stats["late"], "delay": mouth_to_ear, "mos": network.mos(mouth_to_ear, missing)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=sorted(network.PROFILES))
    args = parser.parse_args()
    jitter = load_jitter()
    names = [args.profile] if args.profile else list(network.PROFILES)
    print(f"{'network':16}{'buffer':>14}{'audio missing':>15}{'late pkts':>11}{'mouth-to-ear ms':>17}{'MOS':>6}")
    for name in names:
        arrivals = network.transmit(network.PROFILES[name], SECONDS)
        try:
            measured = jitter.interarrival_jitter(arrivals)
        except NotImplementedError:
            measured = None
        rows = []
        try:
            for delay in FIXED:
                rows.append((f"fixed {delay} ms", play_call(jitter.JitterBuffer(delay), arrivals)))
        except NotImplementedError as exc:
            print(f"{name:16}  not written yet ({exc})")
            continue
        try:
            rows.append(("adaptive", play_call(jitter.AdaptiveJitterBuffer(), arrivals)))
        except NotImplementedError:
            pass
        best = max(r["mos"] for _, r in rows)
        for label, r in rows:
            mark = "  <- best" if r["mos"] == best else ""
            print(f"{name:16}{label:>14}{r['missing']:>14.1%}{r['late']:>11}{r['delay']:>17.0f}{r['mos']:>6.2f}{mark}")
        if measured is not None:
            print(f"{'':16}RFC 3550 interarrival jitter: {measured:.1f} ms")
        print()
    print("Bandwidth per direction, on the wire: G.711 "
          f"{network.bandwidth_kbps(64)} kbps; Opus at 24 kbps {network.bandwidth_kbps(24)} kbps (20 ms packets).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
