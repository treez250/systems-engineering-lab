"""RTP-like packets over a simulated network, and a call quality estimate. Provided.

A sender makes one packet every 20 ms (50 a second), each carrying 20 ms of audio, with a sequence
number and a timestamp, like RTP. The network delays each packet by a base delay plus random jitter,
drops some (independently, or in bursts), and so can reorder them.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

PTIME_MS = 20


@dataclass(frozen=True)
class Packet:
    seq: int
    sent_ms: float


@dataclass(frozen=True)
class Profile:
    name: str
    base_ms: float          # one-way delay with no queueing
    jitter_ms: float        # typical extra delay (the spread)
    loss: float             # chance a packet is lost
    burst: float = 0.0      # chance that the packet after a lost one is lost too
    spike_chance: float = 0.0   # occasional big delay spikes (Wi-Fi retries, mobile handovers)
    spike_ms: float = 0.0


PROFILES = {
    "office LAN": Profile("office LAN", 2, 1, 0.0),
    "home broadband": Profile("home broadband", 25, 8, 0.002),
    "busy Wi-Fi": Profile("busy Wi-Fi", 30, 15, 0.01, burst=0.3, spike_chance=0.02, spike_ms=120),
    "mobile 4G": Profile("mobile 4G", 60, 30, 0.02, burst=0.2, spike_chance=0.01, spike_ms=200),
}


def transmit(profile: Profile, seconds: float = 60, seed: int = 20) -> list[tuple[float, Packet]]:
    """Every packet that arrives, as (arrival_ms, packet), sorted by arrival time."""
    rng = random.Random(seed)
    arrivals, lost_last = [], False
    for seq in range(int(seconds * 1000 / PTIME_MS)):
        sent = seq * PTIME_MS
        lost = rng.random() < (profile.burst if lost_last and profile.burst else profile.loss)
        lost_last = lost
        if lost:
            continue
        delay = profile.base_ms + rng.expovariate(1 / profile.jitter_ms)    # queues add delay, never remove it
        if rng.random() < profile.spike_chance:
            delay += rng.uniform(0.5, 1.0) * profile.spike_ms
        arrivals.append((sent + delay, Packet(seq, sent)))
    return sorted(arrivals, key=lambda a: a[0])


def mos(one_way_ms: float, loss: float) -> float:
    """Estimated listening quality, 1 (bad) to about 4.4 (G.711's best), from the ITU-T G.107 E-model in the
    simplified form of Cole and Rosenbluth (2001), for G.711 with random loss.
    Delay hurts after about 177 ms one way; loss hurts at once."""
    d = one_way_ms
    i_d = 0.024 * d + (0.11 * (d - 177.3) if d > 177.3 else 0.0)
    i_e = 30 * math.log(1 + 15 * loss)
    r = max(0.0, min(100.0, 94.2 - i_d - i_e))
    return round(1 + 0.035 * r + 7e-6 * r * (r - 60) * (100 - r), 2)


def bandwidth_kbps(codec_kbps: float, ptime_ms: float = PTIME_MS, overhead_bytes: int = 40) -> float:
    """Bits on the wire per second, one direction: codec payload plus IPv4, UDP and RTP headers (20 + 8 + 12 bytes)."""
    packets_per_second = 1000 / ptime_ms
    return round(codec_kbps + packets_per_second * overhead_bytes * 8 / 1000, 1)
