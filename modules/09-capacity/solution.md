# Module 9 reference solution

Spoilers. See it with `./lab solution 09`.

## BoundedQueue

A `deque` and a `Condition`. `offer_many` checks `len(items) + len(new) > max_depth` and rejects the whole batch if it does not fit, counting one rejected publish. `take` uses `wait_for(lambda: items, timeout)` and raises `queue.Empty` on timeout. `retry_after_seconds` is `max(1, ceil(depth / drain))`.

All or nothing matters: half a fan-out (25 of 50 agents notified) is worse than none, because nobody knows who missed it.

## Measured on the author's laptop

| Setup | At 60 publishes per second |
|---|---|
| Unbounded (starter) | depth 13,210 and rising, p99 4,292 ms, no rejections |
| Bound 5,000 | depth 4,991, p99 3,685 ms, 158 rejected |
| Bound 700 | depth 675, p99 520 ms, 170 rejected |

Ceiling by worker count: about 1,340 deliveries a second with 8 workers, 5,440 with 32, 21,300 with 128, and over 45,000 with 512 (still rising at the highest rate tried).

## The questions

1. About 1,340 deliveries a second (27 publishes at fan-out 50). Set by worker count times the real time per delivery, about 6 ms.
2. 1,340 x 0.5 is about 670; 700 is close enough, and measured p99 was 520 ms.
3. Wait the Retry-After, with jitter, then try again, or drop the message if it will be stale by then. Immediate retries add load at the worst moment.
4. Your answer depends on your machine. A good answer names the resource that ran out and shows the measurement.

## FairQueue (challenge)

Lanes per tenant (`dict` of `deque`), plus a `deque` of tenants that have work. `take` pops the next tenant, takes one item, and puts the tenant at the back if its lane still has items. A tenant enters the rotation only when its lane goes from empty to non-empty.

Fairness costs the flooding tenant time: its burst now shares the workers. Weighted fair queuing (serve paying or urgent tenants more turns) is a common next step.
