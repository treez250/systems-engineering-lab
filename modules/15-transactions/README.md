# Module 15. Transactions, isolation and replicas: when two things happen at once

Inspired by Martin Kleppmann's "Designing Data-Intensive Applications" (chapters 5 and 7) and the PostgreSQL documentation on transaction isolation.
Time: about 4 and a half hours in all (study guide 50 min, lab 2 h 30 min, challenge 45 min, review 25 min). You build: credit spending that cannot overspend under 20 concurrent requests, and a read router that never shows a user stale data. Challenge: stop write skew on real PostgreSQL.

![Two requests, one balance; one primary, lagging replicas](diagram.svg)

## The problem, as a story

A tenant has 1,000 prepaid credits. Calls cost 10. Twenty calls start at the same moment, each running this:

```python
balance = read_balance()
if balance >= 10:
    write_balance(balance - 10)
```

Every request reads 1,000. Every request writes 990. In the lab's run, 500 calls succeed and the tenant ends with 740 credits: 4,740 credits handed out for free. Nothing crashed. No error was logged.

A week later the team adds read replicas to take load off the database. A user changes their name, the page reloads, and the old name is back. The write worked; the read went to a replica that had not caught up yet.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Transaction | A group of reads and writes that commits completely or not at all (atomicity) |
| Isolation | How much concurrent transactions can see of each other |
| Lost update | Two read-modify-write cycles; the second overwrites the first |
| Write skew | Two transactions each check a rule, then each change different rows; together they break the rule |
| Atomic update | Let the database do the check and the change in one statement |
| Optimistic concurrency | Read a version number; write only if it has not changed; retry if it has |
| Pessimistic locking | Lock the rows first (`SELECT ... FOR UPDATE`); others wait |
| Replica | A copy of the database that applies the primary's changes, a little later |
| Replication lag | How far behind the primary a replica is |
| LSN | Log sequence number: the position in the change log. A replica's applied LSN says how far it got |
| Read-your-writes | After you write, your reads see it |
| Monotonic reads | You never see something older than what you already saw |

## Isolation levels in PostgreSQL

| Level | You see | Still possible |
|---|---|---|
| Read committed (the default) | Committed data as of each statement | Lost updates (read-modify-write), write skew |
| Repeatable read | A snapshot from the start of the transaction; concurrent updates to the same row fail | Write skew |
| Serializable | As if transactions ran one at a time; PostgreSQL aborts one when they conflict | Nothing; your code must retry aborted transactions |

Higher isolation is not free. Serializable aborts more transactions, so every caller must be ready to retry. Often the better fix is in the query: an atomic update, a constraint, or a lock on exactly the rows involved.

## Three fixes for lost updates

1. **Atomic update:** `UPDATE wallets SET balance = balance - 10 WHERE tenant = ? AND balance >= 10`. The database checks and changes in one step. Check the number of rows changed.
2. **Optimistic concurrency:** keep a `version` column. Write only `WHERE version = ?`. If no row changed, someone else won: back off and retry. Good when conflicts are rare; it is also how ETags and `If-Match` work in HTTP APIs.
3. **Pessimistic locking:** `SELECT ... FOR UPDATE`, then decide, then write. Others wait. Good when conflicts are common, or when the rule spans several rows (write skew).

## Replicas, and the guarantees users notice

Replicas spread reads, keep a warm standby, and can sit in other regions. They are always a little behind. Two guarantees hide that from users:

- **Read-your-writes:** remember the LSN of your last write; read only from a node that has applied at least that much, otherwise from the primary.
- **Monotonic reads:** remember the newest version you have read; never accept an older one.

Both cost replica traffic. In the lab, the guarantees moved 74% of reads back to the primary. That is the real trade-off, and why some apps read from the primary for a few seconds after each write instead.

## On Azure

- **Azure Database for PostgreSQL Flexible Server:** PostgreSQL's isolation levels exactly as in this lab, plus read replicas (asynchronous: they lag) and high availability with a standby.
- **Azure SQL Database:** read committed by default, with an optional snapshot mode (READ_COMMITTED_SNAPSHOT is on by default in Azure SQL Database), and readable secondaries.
- **Azure Cosmos DB:** you choose a consistency level per account or request: strong, bounded staleness, session (the default: read-your-writes for each session token), consistent prefix, or eventual. "Session" is exactly the router you build here.

## When to use it, and what it costs

- Any read-modify-write on shared data (balances, inventory, seats, quotas) needs one of the three fixes.
- Costs: retries (optimistic, serializable), waiting (locks), and primary load (consistency for replicas).
- Failure modes: "it works in testing" (no concurrency there); catching retryable errors and not retrying; reading from replicas right after writes; long transactions holding locks.

## On a voice platform

Prepaid minutes, concurrent call limits per tenant, agent availability in a queue ("at least one agent on call"), and "is this number already assigned?" are all lost-update or write-skew problems. Live dashboards read from replicas; the agent who just changed their status must see it immediately.

## Read

- [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html), PostgreSQL documentation
- Designing Data-Intensive Applications, Martin Kleppmann: chapter 5 (replication) and chapter 7 (transactions)
- [Consistency levels in Azure Cosmos DB](https://learn.microsoft.com/azure/cosmos-db/consistency-levels), Microsoft Learn

## Files you will touch

- `labs/15-transactions/credits.py`: `spend_atomic`, `spend_optimistic`
- `labs/15-transactions/replication.py`: `Router.read`
- `labs/15-transactions/oncall_fix.sql`: the challenge

Next: [the lab](lab.md).
