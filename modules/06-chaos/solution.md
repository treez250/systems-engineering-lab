# Module 6 reference solution

Spoilers. See it with `./lab solution 06`.

## The two-word fix

```python
return HttpProvider(provider_url, timeout_seconds=2.0, send_idempotency_key=True)
```

The timeout turns the hang into an error the dialer can handle. The key lets the fake carrier (and a real one) recognize a retry and return the first answer instead of placing a second call.

## resilience.py

- `backoff_delay`: `rand() * min(cap, base * 2 ** (attempt - 1))`.
- `retry`: loops `attempts` times; re-raises on the last attempt, on non-retryable errors, and on `CircuitOpenError`; sleeps only between attempts.
- `CircuitBreaker`: a lock guards the state. An open breaker whose `reset_seconds` have passed moves to `half_open` and lets the current caller through. A failure in `half_open` reopens it at once; any success closes it and resets the count.

## Webhook retry policy (challenge)

```python
if retry_after and retry_after.strip().isdigit():
    return min(CAP_SECONDS, float(retry_after))
return random.random() * min(CAP_SECONDS, BASE_SECONDS * 2 ** (attempts - 1))

should_give_up = status_code == 410 or attempts >= MAX_ATTEMPTS
```

Production defaults: base 2 s, cap 1 hour, 15 attempts, so a delivery keeps trying for about two hours. The experiments shrink these with environment variables so they finish in seconds.

## Receiver de-duplication (challenge)

`BEGIN IMMEDIATE`, then `INSERT OR IGNORE INTO processed_events`. If a row was inserted, do the action. `COMMIT`. Both writes commit together, and the primary key on `event_id` makes concurrent deliveries safe.

## Measured with everything applied

| Experiment | Starter | Reference |
|---|---|---|
| slow-carrier | held (all rang in 12.6 s) | held (12.3 s) |
| carrier-errors | held | held |
| carrier-hangs | 0 of 8 rang; dialer frozen 23 s | recovered in 1.5 s |
| lost-responses | 4 extra calls placed | 0 extra calls |
| crash-during-delivery | counted 7 of 6 | counted 6 of 6 (1 duplicate delivered, ignored) |
| receiver-outage | 19.0 attempts per event; 40 in the busiest second | 6.8 per event; 8 in the busiest second |

## The questions

1. A 503 returns at once, and the starter's dialer simply tries again on its next loop. A hang never returns, so there is no next loop.
2. The retry carried the same idempotency key. The carrier returned the first call's id instead of placing a new one.
3. For up to 10 seconds new calls stay queued without any carrier attempt. That is better than every call waiting 2 seconds for a timeout against a carrier that is clearly down, and it gives the carrier room to recover. The calls ring once the trial call succeeds.
