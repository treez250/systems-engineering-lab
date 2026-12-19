# Module 17. Caching and queues: protect the database, never lose a job

Inspired by the Azure Architecture Center's cache-aside and queue-based load leveling patterns, and by how Kafka and Azure Event Hubs treat events as a log.
Time: about 5 hours in all (study guide 50 min, lab 2 h 45 min, challenge 45 min, review 25 min). You build: a cache with expiry jitter and stampede protection, and a durable job queue with locks, retries and a dead-letter queue. Challenge: a partitioned, replayable event log.

![Cache in front, queue behind](diagram.svg)

## The problem, as a story

Every incoming call looks up its tenant's routing settings. The lookup takes 20 ms in the database. At 500 calls a second, the database spends all day answering the same question.

So someone adds a cache. It works until 9:00 on Monday, when the popular keys all expire in the same second and 500 requests hit the database at once (a "stampede").

Meanwhile, every completed call schedules work: send a webhook, start a transcription, update billing. It runs in a background thread. When the process restarts mid-job, the job is gone. Nobody notices until a customer asks where their transcript is.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Cache-aside | The app reads the cache; on a miss it loads from the database and fills the cache |
| TTL | How long a cached value lives |
| Jitter | Random extra time added to TTLs, so keys do not expire together |
| Stampede (thundering herd) | Many requests miss the same key at once and all hit the database |
| Single flight | One request loads a missing key; the others wait for its result |
| Invalidation | Removing a cached value when the data behind it changes |
| Queue | Messages handed to one worker each, deleted once handled |
| Peek-lock / visibility timeout | A received message is hidden for a while; if not completed in time, it comes back |
| At-least-once | Every message is handled, some more than once. Handlers must be idempotent |
| Dead-letter queue | Where messages go after failing too many times, for a human to inspect |
| Log (event stream) | Events kept in order, read by any number of consumers, each tracking its own position |
| Consumer group, offset | An independent reader of a log, and how far it has read |

## Caching well

- **Cache what is read often and changes rarely.** Tenant settings, routing rules, feature flags: yes. Live call state: no.
- **Every cached value is stale for up to its TTL.** Pick the TTL from how stale it may be, not from how fast you want it.
- **Invalidate on write**, and keep the TTL anyway as a safety net.
- **Jitter** spreads expiries. **Single flight** stops stampedes. In-process single flight only protects one server; across many servers, use a short Redis lock or accept a few duplicate loads.
- **A cache is not a database.** It can evict or lose everything. The app must still work, more slowly, with an empty cache.

## Queues and logs

| | Queue | Log |
|---|---|---|
| After handling | The message is deleted | The event stays, until retention expires |
| Readers | Competing workers share the work | Many independent consumer groups each read everything |
| Ordering | Mostly first in, first out | Strict order within a partition |
| Replay | No | Yes: rewind the offset |
| Good for | Jobs: send this webhook, transcode this file | Facts: call started, call ended, for billing, analytics and audit |
| Azure | Azure Service Bus queues, Azure Storage queues | Azure Event Hubs (also speaks the Kafka protocol) |
| Open source | RabbitMQ, Redis streams, SQS-style queues | Apache Kafka, Redpanda |

Both deliver at least once. Exactly-once *processing* comes from idempotent handlers: record the message id in the same transaction as the side effect (module 6's receiver did exactly that).

## On Azure

- **Azure Managed Redis:** the cache. (Azure Cache for Redis is being retired; see the module 13 field guide.)
- **Azure Service Bus:** queues with peek-lock, lock duration, max delivery count and a dead-letter subqueue: the same rules you build in this lab. The Basic tier has queues; topics need Standard.
- **Azure Event Hubs:** a partitioned log with consumer groups and checkpoints: the challenge.

## When to use it, and what it costs

- Cache when measurements say reads dominate and stale data is acceptable for a known time.
- Queue anything that can happen later or must survive a crash; it also smooths bursts (queue-based load leveling).
- Costs: stale reads and invalidation bugs; another service to run; at-least-once means duplicates; queues hide overload until they grow (module 9).
- Failure modes: caching errors or empty results forever; no dead-letter queue, so a poison message blocks or loops; handlers that are not idempotent.

## On a voice platform

Routing and tenant settings are cached on every call. Transcription, recording upload, webhooks and billing are queued jobs. Call lifecycle events (started, answered, ended) belong on a log, read independently by billing, analytics and audit.

## Read

- [Cache-Aside pattern](https://learn.microsoft.com/azure/architecture/patterns/cache-aside), Azure Architecture Center
- [Queue-Based Load Leveling pattern](https://learn.microsoft.com/azure/architecture/patterns/queue-based-load-leveling), Azure Architecture Center
- [Service Bus dead-letter queues](https://learn.microsoft.com/azure/service-bus-messaging/service-bus-dead-letter-queues), Microsoft Learn

## Files you will touch

- `labs/17-cache-queue/cache.py`: `CacheAside.get` and `invalidate`
- `labs/17-cache-queue/jobqueue.py`: `receive`, `ack`, `fail`
- `labs/17-cache-queue/eventlog.py`: the challenge

Next: [the lab](lab.md).
