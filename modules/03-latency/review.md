# Module 3 review (25 min)

## Cheat sheet

- Know the orders of magnitude: nanoseconds in memory, microseconds on local disk, milliseconds across a network.
- Report p50, p95, p99 and max, with the sample count, the machine and the command.
- Averages hide the tail. Two slow requests in a hundred barely move the mean.
- Nearest-rank percentiles always return a real sample.
- Batch very fast operations; the clock costs tens of nanoseconds.
- Fan-out turns rare slowness into common slowness: 1 - (1 - p)^n.
- Change one thing, then measure again.
- In this lab the slow part was opening a database connection, not the query.

## Flashcards

<details><summary>p99 = 40 ms. What does it mean?</summary>

99% of requests took 40 ms or less. 1 in 100 took longer.

</details>

<details><summary>Why can the average look healthy when users suffer?</summary>

A few very slow requests barely move the mean. Percentiles show them.

</details>

<details><summary>Each of 100 backends is slow 1% of the time. How often is a fan-out request slow?</summary>

1 - 0.99^100, about 63% of the time.

</details>

<details><summary>What is a hedged request?</summary>

If a backend has not answered by about its p95, send a second copy elsewhere and use whichever answers first.

</details>

<details><summary>Why did /healthz take 649 us when the query took 2 us?</summary>

Opening a SQLite connection and setting its pragmas cost about 400 us, on every request.

</details>

<details><summary>Why is p95 of a sum smaller than the sum of the p95s?</summary>

Slow stages rarely line up in the same turn. Adding every stage's worst case counts a coincidence that almost never happens.

</details>

<details><summary>Why do benchmarks batch fast operations?</summary>

Timing one 15 ns call would mostly measure the timer, which costs tens of nanoseconds.

</details>

## Interview questions

**1. An endpoint is slow. How do you find out why?**
Measure first. Get percentiles, not an average. Break one request into stages with timers or a profiler. Compare each stage to the order of magnitude you expect, and look for the one that is off by 10x or more. Change it, and measure again with the same command.

**2. Why do large services care so much about p99?**
Requests fan out to many backends, and a page load makes many requests. A rare slow response becomes something most users see.

**3. How would you reduce tail latency?**
Remove the slow path if you can (cache, precompute, avoid locks). Otherwise hedge or retry slow requests, set timeouts, and keep queues short. Measure the extra load hedging adds.

**4. What makes a benchmark trustworthy?**
Enough samples for the percentile you report, warm-up separated, the machine and versions written down, the exact command recorded, and one change at a time.

## Explain it without notes

Sketch the lab's `/healthz` breakdown from memory, with rough numbers. Then explain to someone why "the database is slow" was the wrong guess.

## Write a decision record

`docs/architecture/adr-0301-connection-reuse.md`: why CallHub reuses connections, the pool size, what happens to a connection after a failed transaction, and what you would watch in production.

## Portfolio write-up

```markdown
## Finding the real cost of a request

**Problem.** A health check took 649 us at the median while its only query took 2 us.
**Approach.** (nearest-rank percentiles; a benchmark from function call to HTTP; one hypothesis tested in isolation)
**Evidence.** (before and after tables, machine and command)
**Tradeoffs.** (pooled connections hold memory and must be reset after failures)
**Next improvement.** (for example: per-stage timers in the access log)
```
