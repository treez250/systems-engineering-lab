"""A jitter buffer: hold packets briefly, then play one frame every 20 ms, in order.

REFERENCE SOLUTION for module 20. Explanation: modules/20-voice/solution.md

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
        self.delay_ms = delay_ms
        self.frames: dict[int, Packet] = {}
        self.seen: set[int] = set()
        self.stats = {"played": 0, "concealed": 0, "late": 0}

    def push(self, packet: Packet, arrival_ms: float) -> None:
        if packet.seq in self.seen:
            return                                         # duplicate
        self.seen.add(packet.seq)
        if arrival_ms > packet.sent_ms + self.delay_ms:   # its moment has passed
            self.stats["late"] += 1
            return
        self.frames[packet.seq] = packet

    def play(self, now_ms: float) -> tuple[str, int]:
        seq = int((now_ms - self.delay_ms) // PTIME_MS)
        if self.frames.pop(seq, None) is not None:
            self.stats["played"] += 1
            return "audio", seq
        self.stats["concealed"] += 1
        return "concealed", seq


def interarrival_jitter(arrivals: list[tuple[float, Packet]]) -> float:
    jitter = 0.0
    for (a_i, p_i), (a_j, p_j) in zip(arrivals, arrivals[1:]):
        d = (a_j - a_i) - (p_j.sent_ms - p_i.sent_ms)
        jitter += (abs(d) - jitter) / 16
    return jitter


class AdaptiveJitterBuffer:
    """Delay = the 97th percentile of recent transit times plus 10 ms, in whole frames: set at call start,
    then grown one frame per 200 ms when needed and shrunk one frame per 2 s."""

    def __init__(self, min_delay_ms: float = 20, max_delay_ms: float = 200):
        self.min_delay_ms, self.max_delay_ms = min_delay_ms, max_delay_ms
        self.current_delay_ms = float(min_delay_ms)
        self.frames: dict[int, Packet] = {}
        self.seen: set[int] = set()
        self.transits: list[float] = []
        self.last_change_ms = float("-inf")
        self.next_seq = None
        self.stats = {"played": 0, "concealed": 0, "late": 0}

    def push(self, packet: Packet, arrival_ms: float) -> None:
        if packet.seq in self.seen:
            return
        self.seen.add(packet.seq)
        self.transits.append(arrival_ms - packet.sent_ms)
        self.transits = self.transits[-250:]                   # the last 5 seconds
        if self.next_seq is not None and packet.seq < self.next_seq:
            self.stats["late"] += 1                            # already played (or concealed) its slot
            return
        self.frames[packet.seq] = packet

    def _target(self) -> float:
        ordered = sorted(self.transits)
        target = ordered[int(0.97 * (len(ordered) - 1))] + 10   # cover 97% of recent packets, plus a margin
        return min(self.max_delay_ms, max(self.min_delay_ms, PTIME_MS * round(target / PTIME_MS)))

    def _retune(self, now_ms: float) -> None:
        if len(self.transits) < 20:
            return
        target = self._target()
        if self.last_change_ms == float("-inf"):              # call start: jump straight to the measured need
            self.current_delay_ms, self.last_change_ms = target, now_ms
        elif target > self.current_delay_ms and now_ms - self.last_change_ms >= 200:
            self.current_delay_ms += PTIME_MS                 # grow fast: late packets are lost audio
            self.last_change_ms = now_ms
        elif target < self.current_delay_ms and now_ms - self.last_change_ms >= 2000:
            self.current_delay_ms -= PTIME_MS                 # shrink slowly: the spike may come back
            self.last_change_ms = now_ms

    def play(self, now_ms: float) -> tuple[str, int]:
        self._retune(now_ms)
        seq = int((now_ms - self.current_delay_ms) // PTIME_MS)
        if self.next_seq is not None:
            if seq < self.next_seq:                             # delay grew: stretch by repeating the last frame
                self.stats["concealed"] += 1
                return "concealed", self.next_seq - 1
            for skipped in range(self.next_seq, seq):           # delay shrank: drop a frame
                self.frames.pop(skipped, None)
        self.next_seq = seq + 1
        if self.frames.pop(seq, None) is not None:
            self.stats["played"] += 1
            return "audio", seq
        self.stats["concealed"] += 1
        return "concealed", seq
