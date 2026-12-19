# Module 3 reference solution

Spoilers. See it with `./lab solution 03`.

## stats.py

```python
def _rank(p, n):
    return max(1, math.ceil(round(p / 100 * n, 9)))   # round() removes float noise

def percentile(samples, p):
    ordered = sorted(samples)
    return ordered[_rank(p, len(ordered)) - 1]
```

`summarize` sorts once and reads every rank from the same sorted list. `histogram` uses `bisect_left`, so a value equal to an edge lands in that edge's bucket.

The float trap: `99.9 / 100 * 1000` is `999.0000000000001`. Without `round`, `ceil` returns 1000, and p99.9 of 1..1000 becomes 1000 instead of 999.

## The pool

`Database` keeps a `LifoQueue` of up to 8 idle connections. LIFO hands out the most recently used connection, which is the one most likely to have warm caches. `_release` rolls back any open transaction before a connection goes back. That is the line that keeps one request's failure from leaking into the next request.

Measured on the author's laptop, quick mode:

| | Before | After |
|---|---|---|
| GET /healthz p50 | 649 us | 106 us |
| POST /v1/call-sessions p50 | 1.75 ms | 0.59 ms |
| Connections opened for the HTTP rows | one per request | 2 |

## The voice pipeline answers

1. Streaming speech out helps most: p50 1,578 to 1,154 ms (about 420 ms) and p95 2,162 to 1,573 ms. It removes waiting for a whole synthesized sentence, the largest stage after the silence wait. Shortening the silence wait saves a fixed 200 ms, but risks cutting speakers off mid-pause. Halving translation saves only about 70 ms at p50.
2. The p95 of each stage happens in a different 5% of turns. They rarely coincide, so the p95 of the sum is lower than the sum of the p95s.
3. A good answer names a stage and a method, such as timestamping the end-of-speech event and the first audio byte in real calls.

## Challenge

```python
def p_any_slow(p_slow, n):
    return 1 - (1 - p_slow) ** n

# per backend, with hedging:
if hedge_after_ms is not None and latency > hedge_after_ms:
    latency = min(latency, hedge_after_ms + draw(rng))
```

With 100 backends, 1% at 1,000 ms: about 63% of requests take 1,000 ms, so p99 is 1,000 ms. With a hedge after 50 ms, p99 drops to about 60 ms. The cost: every backend slower than 50 ms gets a second request, about 1% extra load here. Hedging hurts when slowness comes from overload, because the extra requests add more load to the thing that is already struggling.
