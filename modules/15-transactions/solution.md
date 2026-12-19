# Module 15 reference solution

Spoilers. See it with `./lab solution 15`.

## credits.py

```python
def spend_atomic(conn, tenant, amount):
    cursor = conn.execute(
        "UPDATE wallets SET balance = balance - ?, version = version + 1 WHERE tenant = ? AND balance >= ?",
        (amount, tenant, amount))
    return cursor.rowcount == 1
```

`spend_optimistic` loops: read `balance, version`; return False if too low; do the work; `UPDATE ... WHERE tenant = ? AND version = ?`; return True if one row changed; otherwise sleep a random 0 to 2 ms and retry. Without the jitter, 20 threads that lose together retry together, and one of them eventually runs out of attempts (it happened in the first run of this lab).

## replication.py

```python
needed = max(session.last_write_lsn, session.last_read_lsn)
fresh = [r for r in self.replicas if r.applied_lsn >= needed]
node = self.rng.choice(fresh) if fresh else self.primary
got = node.get(key)
if got is not None:
    session.last_read_lsn = max(session.last_read_lsn, got[0])
```

A first version raised `last_read_lsn` to the node's whole applied LSN. It was correct but sent 99% of reads to the primary: after one primary read, no replica was ever "fresh enough". Tracking the version actually read is enough for both guarantees, because replicas apply the log in order.

## Measured

| | spends ok | final | free credits |
|---|---|---|---|
| naive | 500 | 740 | 4,740 |
| atomic | 100 | 0 | 0 |
| optimistic | 100 | 0 | 0 |

Router: 0 stale own writes, 0 backwards reads, 25.7% of 16,000 reads on replicas.

PostgreSQL 17, naive check-then-update: READ COMMITTED 0 on call, REPEATABLE READ 0 on call, SERIALIZABLE 1 on call with 1 failed transaction.

## The questions

1. The atomic update is one statement. Optimistic reads, works for 1 ms, then writes, and losers retry. Optimistic wins when the decision cannot be a single SQL statement (it calls another service, or runs complex logic) and conflicts are rare.
2. Lower lag on a replica (more replicas close to the primary, synchronous replication for some), per-key tokens instead of per-session ones, or reading from the primary only for a few seconds after a write. Each trades freshness, cost or complexity.
3. The session token: `last_write_lsn` and `last_read_lsn`. Cosmos DB returns a session token with each response; the SDK sends it back so reads see at least that state.

## Challenge: oncall_fix.sql

```sql
SELECT count(*) FROM (SELECT name FROM agents WHERE on_call FOR UPDATE) AS locked;
UPDATE agents SET on_call = false WHERE name = :'me' AND (SELECT count(*) FROM agents WHERE on_call) > 1;
```

Result on PostgreSQL 17: READ COMMITTED 1 on call (the second transaction waited for the lock, then re-checked); REPEATABLE READ and SERIALIZABLE 1 on call with one transaction failed ("could not serialize access"), which the app retries and then refuses.
