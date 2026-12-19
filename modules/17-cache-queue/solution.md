# Module 17 reference solution

Spoilers. See it with `./lab solution 17`.

## cache.py

```python
cached = self.backend.get(key)
if cached is not None:
    return json.loads(cached)                         # hit
with self._lock_for(key):                             # single flight
    cached = self.backend.get(key)                    # check again: someone may have loaded it
    if cached is not None:
        return json.loads(cached)
    value = loader()
    self.backend.set(key, json.dumps(value).encode(), self.ttl * (1 + self.rng.uniform(0, self.jitter)))
    return value
```

The second look inside the lock is what turns 50 waiting threads into 1 load and 49 hits.

## jobqueue.py

`receive` runs inside `BEGIN IMMEDIATE`: select the oldest visible message, dead-letter it if it has reached `max_deliveries`, otherwise push `visible_at` forward by `lock_seconds` and count a delivery. Because the select and the update happen under SQLite's write lock, two workers can never take the same message. `ack` deletes; `fail` sets `visible_at` to now.

## Measured on the author's Mac

| | Starter | Reference |
|---|---|---|
| 50 simultaneous cold requests | 50 database queries | 1 |
| 200 warm requests | 200 queries, 22.9 ms each | 0 queries, 1.4 us each (Redis: 270 us) |
| 500 jobs, 10% crashes, 5 poison | not written | 495 done once, 5 dead-lettered, 0 left, 568 attempts |

## The questions

1. Redis is a network round trip away (here through Docker); in-process memory is not. Redis is shared by all servers, survives app restarts, and holds more than one process should.
2. Crashed attempts (no ack; the lock expired and the job was retried) and poison retries until dead-lettering. Each finished job inserted its id with `INSERT OR IGNORE` in the same step as the side effect, so a retry of a job that had actually finished changed nothing.
3. Each server would load the key once: 20 loads instead of 1, usually fine. For expensive loads, take a short Redis lock (`SET key NX PX`) before loading, or serve the stale value while one server refreshes it.
4. Example: tenant settings and routing rules, 60 s TTL plus invalidation on save; never live call state or credit balances.

## Challenge

`EventLog.append` picks `zlib.crc32(key) % partitions` (Python's `hash()` changes between runs), appends, and returns the offset. `ConsumerGroup` stores the last committed offset per partition; `poll` reads from `committed + 1`; `seek(p, n)` sets `committed = n - 1`. Re-billing Tuesday: create a new consumer group (or seek billing's) to Tuesday's offsets and replay. Azure Event Hubs keeps events for its retention period for exactly this.
