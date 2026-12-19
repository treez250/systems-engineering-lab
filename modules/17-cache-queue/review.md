# Module 17 review (25 min)

## Cheat sheet

- Cache-aside: read the cache, load on a miss, store with a TTL. Invalidate on write; keep the TTL as a safety net.
- Add jitter to TTLs. Use single flight so one request loads a missing key.
- A cache may lose everything; the app must still work without it.
- Queues hand each message to one worker; peek-lock hides it; no completion, and it comes back.
- At-least-once delivery means idempotent handlers.
- Count deliveries; dead-letter after a limit; someone must look at the dead-letter queue.
- Logs keep events in order per partition; consumer groups read independently and can replay.
- Azure: Managed Redis (cache), Service Bus (queues), Event Hubs (logs, Kafka-compatible).

## Flashcards

<details><summary>What is a cache stampede, and two ways to prevent it?</summary>

Many requests miss the same key at once and all hit the database. Prevent it with jittered TTLs and single-flight loading.

</details>

<details><summary>Why keep a TTL if you invalidate on every write?</summary>

Invalidations can be missed (a crash, a bug, a write from another system). The TTL bounds how long a wrong value can live.

</details>

<details><summary>What is peek-lock?</summary>

Receiving a message hides and locks it instead of deleting it. Complete it to delete it; if the lock expires, it becomes visible again.

</details>

<details><summary>What is a dead-letter queue for?</summary>

Messages that failed too many times, set aside so they stop retrying and a person can inspect them.

</details>

<details><summary>Queue or log for "call ended" events used by billing, analytics and audit?</summary>

A log: each consumer group reads every event independently, and billing can replay after a bug.

</details>

<details><summary>Why did a Redis read take far longer than an in-process read?</summary>

Every Redis read is a network round trip. It is still much faster than the database, and shared by every server.

</details>

## Interview questions

**1. How do you keep a cache consistent with the database?**
Write to the database first, then invalidate (delete) the cached key, and keep a TTL as a bound. Accept that reads are stale for up to the TTL, or for strong freshness skip the cache for that data. Updating the cache instead of deleting invites races between two writers.

**2. Design reliable background jobs.**
A durable queue with peek-lock and a lock duration longer than the job; idempotent handlers keyed by message id; retries with backoff; a max delivery count and a monitored dead-letter queue; and metrics on queue depth and age.

**3. Kafka or a queue?**
A queue when each job should be done once by any worker and then forgotten. A log when several systems need the same events, in order per key, with replay.

## Explain it without notes

Draw a message's life: enqueued, received (locked), worker crashes, lock expires, received again, completed. Then draw a poison message ending in the dead-letter queue.

## Write a decision record

`docs/architecture/adr-1701-cache-and-jobs.md`: what CallHub caches and for how long; which background work goes on Service Bus queues; which events go on Event Hubs; how duplicates are made harmless.

## Portfolio write-up

```markdown
## Caching and durable jobs for a calling platform

**Problem.** Repeated 20 ms lookups loaded the database; jobs vanished on restart.
**Approach.** (cache-aside with jitter and single flight; a peek-lock queue with dead-lettering; a replayable log)
**Evidence.** (stampede: 50 queries to 1; 495 of 500 jobs done exactly once despite 10% crashes, 5 poison dead-lettered; in-process vs Redis latency)
**Tradeoffs.** (stale reads up to the TTL; duplicates handled by idempotency)
**Next improvement.** (for example: a Redis lock for single flight across servers)
```
