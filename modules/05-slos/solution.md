# Module 5 reference solution

Spoilers. See it with `./lab solution 05`.

## The calculator

```python
def burn_rate(slo, good, total):
    return 0.0 if total == 0 else ((total - good) / total) / (1 - slo)

def firing_alerts(events, now, slo, time_scale=1.0):
    def rate(window):
        start = now - window * time_scale
        return burn_rate(slo, *availability([e for e in events if start < ts(e) <= now]))
    return [name for name, long, short, threshold, _ in ALERT_RULES
            if rate(long) > threshold and rate(short) > threshold]
```

`error_budget` returns consumed above 1.0 when the budget is overspent; `remaining` goes negative, which a report can show plainly.

## Measured

After 30 healthy seconds and 90 seconds at a 10% fault rate, with time scale 1/60: availability 94.306%, budget used 1138.9%, fast-burn long window 20.01x and short window 20.16x. All three alerts fired. With a 40-second fault, the fast-burn long window stays under 14.4x, so it does not page.

## The three questions

1. Without the short window, the page keeps firing for up to an hour after recovery, because the long window still contains the bad minutes. On-call gets paged for something already over.
2. The fault injector fails requests instantly. Fast failures do not hurt latency. (Real outages often hurt both: timeouts are slow failures.)
3. Automatic retries turn one failed user action into several failed requests, inflating the bad count. Count per user action (with idempotency keys, per key) or measure at the client.

## Challenge

```python
for row in rows:
    created, delivered = row["created_at"], row["delivered_at"]
    if delivered is None:
        if now - created > threshold_seconds:
            total += 1          # already late, whatever happens next
        continue                # still has time: not counted yet
    total += 1
    on_time += delivered - created <= threshold_seconds
```

Pending rows are left out until they are late. Counting them early would mark healthy, in-flight deliveries as failures.
