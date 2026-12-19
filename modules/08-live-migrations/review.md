# Module 8 review (25 min)

## Cheat sheet

- Expand, dual write, backfill, verify, switch reads, contract.
- Until contract, rollback is a flag flip, because the old shape is still complete.
- Add new columns nullable, with no default: instant, and old code ignores them.
- Backfill in small batches, each a short transaction, with a pause between.
- Touch only rows still missing the new value: idempotent, and never overwrites live writes.
- Save a checkpoint after every batch.
- Verify every row, not just counts. Chunked checksums scale.
- Contract last, after the code no longer reads the old shape anywhere.

## Flashcards

<details><summary>Why add the new column as nullable?</summary>

Old rows have no value yet, and old code does not write it. NOT NULL would break both. In SQLite and Postgres it is also instant.

</details>

<details><summary>What does dual writing protect?</summary>

Rows written during the migration have both shapes, so the backfill only needs to handle old rows, and switching reads never finds a gap.

</details>

<details><summary>Why WHERE destination_type IS NULL in the backfill?</summary>

So a re-run changes nothing, and a fresh live write is never overwritten by an older value.

</details>

<details><summary>When does rollback stop being a flag flip?</summary>

At the contract step, when the old column is dropped or stops being written.

</details>

<details><summary>Why small batches?</summary>

Each batch holds the write lock. Small batches keep every live writer's wait short.

</details>

<details><summary>Why are counts not enough to verify?</summary>

The right number of rows can still hold wrong values. Compare content, row by row or by chunk hashes.

</details>

<details><summary>What does a chunk checksum give you?</summary>

A cheap way to find which part of two copies differs, without comparing every row across the network.

</details>

## Interview questions

**1. How do you rename a column on a live table?**
Expand and contract: add the new column, write both, backfill in batches, verify, switch reads, then stop writing and drop the old one in a later release. Each step is deployable and reversible until the last.

**2. How do you backfill a billion rows safely?**
Batch by primary key, short transactions, throttled, idempotent (only rows still missing the value), checkpointed, monitored for its effect on live latency, and verified by sampling or checksums before anything depends on it.

**3. How do you know a migration worked?**
Counts match, every row's new shape equals its old meaning (or chunk checksums match), and the application runs reading the new shape for a while with the old one still available.

**4. What is the riskiest moment?**
The contract step, because it is the one you cannot undo with a flag. Delay it, and search for every reader of the old shape first.

## Explain it without notes

Draw the six steps and mark, for each, who reads, who writes, and how you would roll back.

## Write a decision record

`docs/architecture/adr-0801-destination-columns.md`: why split the column, the step plan, the batch size and pause, the verification, and the conditions for contracting.

## Portfolio write-up

```markdown
## A live schema migration under traffic

**Problem.** Destinations were one string; reports needed a type, without downtime.
**Approach.** (expand and contract; dual writes behind flags; batched, idempotent, resumable backfill; verification)
**Evidence.** (200,000 rows backfilled in 25 s while 50,415 requests succeeded; verify output; crash and resume)
**Tradeoffs.** (dual-write code to remove later; slowest batch 156 ms of writer wait)
**Next improvement.** (for example: adapt batch size to observed live latency)
```
