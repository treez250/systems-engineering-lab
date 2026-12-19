# Module 20 reference solution

Spoilers. See it with `./lab solution 20`.

## JitterBuffer

```python
def push(self, packet, arrival_ms):
    if packet.seq in self.seen:
        return
    self.seen.add(packet.seq)
    if arrival_ms > packet.sent_ms + self.delay_ms:
        self.stats["late"] += 1
        return
    self.frames[packet.seq] = packet

def play(self, now_ms):
    seq = int((now_ms - self.delay_ms) // PTIME_MS)
    if self.frames.pop(seq, None) is not None:
        self.stats["played"] += 1
        return "audio", seq
    self.stats["concealed"] += 1
    return "concealed", seq
```

## interarrival_jitter

```python
for (a_i, p_i), (a_j, p_j) in zip(arrivals, arrivals[1:]):
    d = (a_j - a_i) - (p_j.sent_ms - p_i.sent_ms)
    jitter += (abs(d) - jitter) / 16
```

## Measured on the author's Mac

| Network | Best fixed buffer | Its MOS | Adaptive (challenge) | Adaptive delay |
|---|---|---|---|---|
| Office LAN | 40 ms | 4.40 | 4.41 | 40 ms |
| Home broadband | 80 ms | 4.36 | 4.16 | 81 ms |
| Busy Wi-Fi | 120 ms | 3.95 | 3.67 | 127 ms |
| Mobile 4G | 200 ms | 3.52 | 3.35 | 199 ms |

No single fixed delay wins everywhere. Averaged over the four networks, a fixed 200 ms buffer and the adaptive one score about the same (3.93 to 3.96 vs 3.90 to 3.95 over three random seeds), but the fixed one adds 160 ms the office LAN does not need.

## The questions

1. A fixed 200 ms buffer is safe everywhere but makes good networks feel slow: on the LAN the call goes from 60 to 220 ms mouth-to-ear. That is the case for adapting.
2. To loss: the busy Wi-Fi network loses 2.0% of packets outright, in bursts. A jitter buffer cannot recover packets that never arrive; only concealment (or forward error correction, which Opus supports) helps.
3. RFC 3550 jitter is a smoothed average of differences between consecutive packets. The buffer must cover the largest delays it will see, including spikes of 100 to 200 ms that the average barely registers.

## Challenge: AdaptiveJitterBuffer

Keep the last 250 transit times (5 seconds). Target = the 97th percentile plus 10 ms, rounded to whole frames, clamped between 20 and 200 ms. At the start of the call, jump to the target. After that, grow one frame per 200 ms when needed, and shrink one frame per 2 seconds. When the delay grows, repeat a frame (stretch); when it shrinks, drop one. Packets for slots already played count as late.
