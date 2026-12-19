# Module 6 lab: four experiments fail; make them pass

The experiment runner starts a fake carrier, a fake customer receiver, and CallHub as a real child process it can kill. You do not need to run CallHub yourself.

## Stage 1. Run the baseline

```bash
python3 labs/06-chaos/experiment.py --list
python3 labs/06-chaos/experiment.py slow-carrier
python3 labs/06-chaos/experiment.py carrier-errors
```

Both hold on the starter. On the author's laptop:

```text
== slow-carrier
    slowest POST /v1/call-sessions: 3.8 ms
    calls ringing: 8 of 8
    time until all rang: 12.6 s
    most calls waiting at once: 8
  hypothesis HELD
== carrier-errors
    calls ringing: 20 of 20 after 0.8 s
    carrier requests / injected errors: 43 / 23
    calls placed twice: 0
  hypothesis HELD
```

The API stays fast because the dialer works in the background. Notice the cost anyway: one dialer, 1.5 s per carrier answer, 8 calls, 12.6 s.

- [ ] I can explain why the API stayed fast while the carrier was slow

## Stage 2. Trigger the problems

```bash
python3 labs/06-chaos/experiment.py carrier-hangs
python3 labs/06-chaos/experiment.py lost-responses
```

```text
== carrier-hangs
    calls ringing 20 s after recovery: 0 of 8
    seconds since the dialer last looped: 23.0
    carrier requests still hanging: 1
  hypothesis DID NOT HOLD
== lost-responses
    calls ringing: 15 of 15 after 0.3 s
    answers lost: 4
    calls placed more than once: 3
    extra calls the carrier placed: 4
  hypothesis DID NOT HOLD
```

Read the reports in `results/06-chaos/`. For carrier-hangs, the key line is "seconds since the dialer last looped". The carrier recovered; the dialer did not.

See the hang with your own eyes. Three terminals:

```bash
./lab fake-provider --port 8082
```

```bash
CALLHUB_PROVIDER_URL=http://127.0.0.1:8082 ./lab serve
```

```bash
curl -s -X POST localhost:8082/admin/faults -d '{"mode": "hang"}'
curl -s -X POST localhost:8080/v1/call-sessions -H "Authorization: Bearer sk_test_demo_company_local_only" -d '{"destination": "+15551234567"}'
curl -s localhost:8080/metrics
curl -s localhost:8080/debug/threads
```

In `/metrics`, `dialer_last_tick` stops moving. In the thread dump, the `dialer` thread ends in `socket.py ... readinto`: it is waiting for bytes that will never come.

```bash
./lab check 06
```

- [ ] I can say, for each failed experiment, the one missing defense

## Stage 3. Implement the defenses

**1. Timeout and idempotency key.** In `apps/callhub/callhub/calls/provider.py`, change `make_provider()` so the HTTP carrier client gets `timeout_seconds=2.0` and `send_idempotency_key=True`. Two words of code; the most important change in this module.

**2. Backoff with full jitter.** In `platform/resilience.py`, `backoff_delay(attempt, base, cap, rand)` returns `rand() * min(cap, base * 2 ** (attempt - 1))`.

**3. Retry.** `retry(fn, attempts, ...)` calls `fn`. On an exception: if it was the last attempt, or `retryable(exc)` is false, or it is a `CircuitOpenError`, re-raise. Otherwise sleep `backoff_delay(attempt, ...)` and try again. No sleep after the last attempt.

**4. Circuit breaker.** States `closed`, `open`, `half_open`.

- closed: call through. Count failures in a row; a success resets the count. At `failure_threshold`, open it and note the time.
- open: raise `CircuitOpenError` without calling, until `reset_seconds` have passed. Then go to half_open.
- half_open: let one call through. Success closes it. Failure opens it again.

Use the injected `clock`, never `time.monotonic()` directly, so the tests can move time. The dialer already wraps every carrier call as `breaker.call(lambda: retry(...))`.

```bash
./lab check 06
```

- [ ] `test_resilience.py` passes

## Stage 4. Measure and explain

```bash
python3 labs/06-chaos/experiment.py carrier-hangs
python3 labs/06-chaos/experiment.py lost-responses
```

With the reference solution:

```text
== carrier-hangs
    time to recover: 1.5 s
    seconds since the dialer last looped: 0.1
  hypothesis HELD
== lost-responses
    answers lost: 6
    calls placed more than once: 0
    extra calls the carrier placed: 0
  hypothesis HELD
```

Answer in `results/06-chaos.md`:

1. Why does the carrier-errors experiment pass even without your changes, while carrier-hangs fails?
2. Answers were still lost after your fix. Why were no calls placed twice?
3. Your breaker opens after 5 failures and waits 10 seconds. What does a customer see during those 10 seconds? Is that better than the alternative?

**What this does not prove:**

- That 2 seconds is the right timeout for a real carrier. Measure its p99 first.
- Anything about faults you did not inject: DNS failures, TLS errors, a carrier returning 200 with nonsense.
- That one dialer is enough. Slow-carrier shows throughput is one call per carrier latency.

- [ ] `results/06-chaos.md` has the before and after numbers for all four experiments

## Challenge: polite retries, and a receiver that counts once

Less help. Two experiments still fail:

```bash
python3 labs/06-chaos/experiment.py crash-during-delivery
python3 labs/06-chaos/experiment.py receiver-outage
```

```text
== crash-during-delivery
    deliveries that arrived twice: 1
    completed calls the customer counted: 7 (true number: 6)
== receiver-outage
    attempts while the receiver was down: 760 (19.0 per event)
    busiest second after recovery: 40 requests
```

**Part A.** `apps/callhub/callhub/notifications/retry.py`: exponential backoff with full jitter, honor `Retry-After` (in seconds, capped), give up after `MAX_ATTEMPTS` or at once on `410 Gone`.

**Part B.** `labs/06-chaos/receiver_logic.py`: make `handle_event` safe to run twice for the same event, including two deliveries at the same moment. The record "I processed this event" and the business action must commit together.

Target, from the reference solution: 6.8 attempts per event during the outage, at most 8 requests in the busiest second after recovery, and 6 of 6 completed calls counted once.

Then explain: the crash still delivered one event twice. Why is that correct, and whose job is it to cope?

Next: [review](review.md).
