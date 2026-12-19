"""A jitter buffer: hold packets briefly, then play one frame every 20 ms, in order.

MODULE 20 (real-time voice) - you write JitterBuffer. Tests: ./lab check 20

Packets arrive unevenly and sometimes out of order. A speaker must get exactly one 20 ms frame every 20 ms.
The buffer waits `delay_ms` after a packet was sent before playing it, so late packets still arrive in time.

  push(packet, arrival_ms)   a packet arrived. Ignore duplicates. A packet whose play time has already
                             passed is "late": count it and drop it (playing it now would be worse).
  play(now_ms)               called every 20 ms with the play time. Return ("audio", seq) if the frame for
                             that time arrived, else ("concealed", seq): the speaker gets a guess
                             (repeat or fade the last frame) instead of a gap.
  The frame due at time t is seq = (t - delay_ms) // 20, played at sent_ms + delay_ms.
  stats: {"played": n, "concealed": n, "late": n}

Bigger delay_ms: fewer late packets, more delay. That trade-off is the whole module.
"""

from __future__ import annotations

from network import PTIME_MS, Packet


class JitterBuffer:
    def __init__(self, delay_ms: float):
        raise NotImplementedError("Module 20: implement JitterBuffer")

    def push(self, packet: Packet, arrival_ms: float) -> None:
        raise NotImplementedError

    def play(self, now_ms: float) -> tuple[str, int]:
        raise NotImplementedError


def interarrival_jitter(arrivals: list[tuple[float, Packet]]) -> float:
    """RFC 3550's interarrival jitter, in ms, over arrivals in arrival order:
    D = (arrival_j - arrival_i) - (sent_j - sent_i) for consecutive arrivals i, j;  J += (abs(D) - J) / 16."""
    raise NotImplementedError("Module 20: implement interarrival_jitter()")


class AdaptiveJitterBuffer:
    """MODULE 20 CHALLENGE: choose the delay from the network instead of guessing it.

    Same push/play/stats as JitterBuffer, but start at min_delay_ms and adapt: estimate jitter as packets
    arrive (RFC 3550 style, or a high percentile of recent transit-time variation), and set the delay to cover
    it, between min_delay_ms and max_delay_ms. Only change the delay during silence or one frame at a time:
    jumps are audible. current_delay_ms is read by the experiment.
    """

    def __init__(self, min_delay_ms: float = 20, max_delay_ms: float = 200):
        raise NotImplementedError("Module 20 challenge: implement AdaptiveJitterBuffer")
