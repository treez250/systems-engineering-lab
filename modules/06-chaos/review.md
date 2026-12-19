# Module 6 review (30 min)

## Cheat sheet

- Chaos engineering is an experiment: steady state, hypothesis, one fault, measure, fix.
- Every network call needs a timeout. A hang without a timeout is forever.
- Retry only what might succeed later, a bounded number of times, with backoff and jitter.
- Full jitter: random between 0 and min(cap, base x 2^(attempt - 1)).
- Retrying an operation with side effects needs an idempotency key.
- Circuit breaker: closed, open (fail fast), half-open (one trial call).
- Delivery across a crash is at-least-once. The receiver de-duplicates by event id, in the same transaction as the action.
- When a dependency recovers, do not flood it: jittered retries spread the load.

## Flashcards

<details><summary>Why is a hang worse than an error?</summary>

An error returns at once, so code can react. A hang without a timeout never returns, and holds a thread or a worker with it.

</details>

<details><summary>What does jitter fix?</summary>

Clients that failed together retrying together, again and again. Randomness spreads the retries out.

</details>

<details><summary>When is retrying wrong?</summary>

For errors that cannot succeed (a 400), for side effects without an idempotency key, and against an overloaded dependency without backoff.

</details>

<details><summary>What does a circuit breaker protect?</summary>

Your own resources (threads, time, queues) from a dependency that is clearly down, and the dependency from more load while it recovers.

</details>

<details><summary>Why did the crash experiment deliver one event twice even after the fix?</summary>

The event was sent, and CallHub died before recording success. After restart it cannot know, so it sends again. That is at-least-once delivery.

</details>

<details><summary>How does a receiver make duplicates harmless?</summary>

It records the event id and does the business action in one transaction, with a unique constraint on the id. A second delivery finds the id and does nothing.

</details>

<details><summary>What is a steady-state hypothesis?</summary>

A measurable statement of normal behavior that should stay true during the fault, such as "every call rings within 20 seconds".

</details>

## Interview questions

**1. A dependency is flaky. How do you call it safely?**
Timeout on every call, sized from its measured latency. Retry transient failures with capped exponential backoff and full jitter, a bounded number of times. Make the call idempotent with a key if it has side effects. Put a circuit breaker around it so a full outage fails fast. Measure all of it.

**2. Explain at-least-once delivery and its consequence.**
A sender that might crash between sending and recording success must send again after restart, so some messages arrive twice. Exactly-once delivery across a network is not achievable in general; exactly-once *processing* is, with de-duplication at the receiver.

**3. How would you introduce chaos engineering to a team?**
Start small, in a test environment, with one steady-state metric and one fault the team already fears. Write the hypothesis down first. Fix what it finds. Grow the blast radius only as confidence grows.

**4. What is a thundering herd?**
Many clients doing the same thing at the same moment, such as all retrying when a service comes back. It can knock the service down again. Jitter and backoff prevent it.

## Explain it without notes

Tell the carrier-hangs story from memory: what failed, why the restart was needed, and which single line of code prevents it.

## Write a decision record

`docs/architecture/adr-0601-carrier-calls.md`: timeout value and how you would pick it for real, retry policy, breaker thresholds, and why the dialer sends an idempotency key.

## Portfolio write-up

```markdown
## Chaos experiments for a calling platform

**Problem.** CallHub had never been watched failing. A hang froze the dialer; lost answers rang customers twice.
**Approach.** (steady-state hypotheses; a fake carrier and receiver; SIGKILL; timeouts, jittered retries, a breaker, idempotency keys)
**Evidence.** (six experiments before and after, with numbers)
**Tradeoffs.** (fail-fast windows during breaker open; at-least-once delivery pushes de-duplication to receivers)
**Next improvement.** (for example: several dialer workers; run the experiments on a schedule)
```
