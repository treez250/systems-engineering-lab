# Module 15 review (25 min)

## Cheat sheet

- Read-modify-write on shared data is a race. Fix it with an atomic update, optimistic versions, or locks.
- Check `rowcount`: it tells you whether your conditional update won.
- Optimistic concurrency: version column, `WHERE version = ?`, retry with jitter.
- Write skew: two transactions, two different rows, one broken rule. Lock the rows the rule reads, or use SERIALIZABLE and retry.
- PostgreSQL: read committed by default; repeatable read is a snapshot; serializable aborts conflicting transactions.
- Replicas lag. Read-your-writes and monotonic reads need a token (an LSN or version) per session.
- Guarantees cost replica traffic. Cosmos DB's "session" consistency is the same idea.

## Flashcards

<details><summary>What is a lost update?</summary>

Two requests read the same value, both compute a new one, and the second write overwrites the first.

</details>

<details><summary>Why does UPDATE ... SET balance = balance - 10 WHERE balance >= 10 fix it?</summary>

The database reads, checks and writes the row in one atomic step, holding the row lock; no other update can slip in between.

</details>

<details><summary>What is write skew?</summary>

Two transactions read the same rows, check a rule, then update different rows. Each is fine alone; together they break the rule. No row is written twice, so snapshot isolation does not notice.

</details>

<details><summary>What must your code do when PostgreSQL reports a serialization failure?</summary>

Roll back and retry the whole transaction, ideally with backoff.

</details>

<details><summary>What does read-your-writes need from a router?</summary>

The position (LSN) of the session's last write, and a replica that has applied at least that much; otherwise the primary.

</details>

<details><summary>What is Cosmos DB's default consistency level?</summary>

Session: each client session sees its own writes and reads in order.

</details>

## Interview questions

**1. How do you stop two requests from overspending a balance?**
Do the check in the write: a conditional atomic update and check the affected rows. Or optimistic concurrency with a version column and retries. Or lock the row with `SELECT ... FOR UPDATE`. Then add a constraint (`CHECK (balance >= 0)`) as the last line of defence.

**2. Explain isolation levels with an example.**
Read committed shows each statement the latest committed data, so read-modify-write can lose updates. Repeatable read gives a snapshot and rejects concurrent updates to the same row, but allows write skew. Serializable makes the outcome equivalent to some serial order by aborting conflicting transactions, so clients retry.

**3. A user updates their profile and still sees the old one. Why, and how do you fix it?**
The read went to a lagging replica. Route reads after a write to a replica that has caught up to the write's LSN, or to the primary, using a per-session token; or read from the primary for a short time after writes.

## Explain it without notes

Draw two timelines (request A and request B) reading 1,000 credits and both writing 990. Then redraw them with the atomic update.

## Write a decision record

`docs/architecture/adr-1501-credits-and-replicas.md`: how CallHub spends prepaid minutes safely, which isolation level it uses, and which reads may go to replicas.

## Portfolio write-up

```markdown
## Concurrency bugs, reproduced and fixed

**Problem.** Concurrent spends gave away 4,740 credits; replica reads showed users stale data 4,906 times.
**Approach.** (atomic conditional update; optimistic versions with jittered retries; session tokens for replica routing; row locks against write skew)
**Evidence.** (race.py before and after; the replication simulation; the PostgreSQL isolation table)
**Tradeoffs.** (retries; replica share fell to 26%)
**Next improvement.** (for example: per-key tokens, or reading from the primary for N seconds after a write)
```
