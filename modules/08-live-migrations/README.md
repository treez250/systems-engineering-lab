# Module 8. Live migrations: change the shape of data while it is being written

Inspired by Discord's public writing on migrating trillions of messages to a new database.
Time: about 4 and a half hours in all (study guide 40 min, lab 2 h 45 min, challenge 40 min, review 25 min). You build: an expand and contract migration with dual writes, a resumable backfill and verification, done while traffic keeps writing. Challenge: chunked checksums to find exactly where two copies differ.

![Expand and contract](diagram.svg)

## The problem, as a story

Every call session stores its destination as one string: `"queue:sales"`, `"+15551234567"` or `"sip:alice@pbx.example"`. Reports now need to filter by kind, and parsing strings in every query is slow and error-prone.

So the data should become two columns: `destination_type` and `destination_value`.

The tempting plan: stop CallHub, rewrite the table, start CallHub. With 200,000 rows that takes seconds. With 2 billion it takes days, and customers cannot place calls while you wait. The other tempting plan, change the code and the table at the same moment, breaks the moment one server runs old code against new data.

## Expand and contract, in six steps

| Step | What you do | Who reads | Who writes | Rollback |
|---|---|---|---|---|
| 1. Expand | Add the new columns, nullable | old | old | Drop the columns |
| 2. Dual write | New code writes both shapes | old | both | Flip the write flag |
| 3. Backfill | Fill old rows in small batches | old | both | Nothing to undo |
| 4. Verify | Count and compare every row | old | both | Nothing to undo |
| 5. Switch reads | Read from the new columns | new | both | Flip the read flag |
| 6. Contract | Stop writing the old column, then drop it | new | new | A reverse migration |

Until step 6, the old column is complete and correct, so rollback is one flag. After step 6 it is gone, and rolling back means writing a new migration in the other direction. That line is the most important thing to know about any migration: where it stops being reversible.

## Backfills that do not hurt production

- **Small batches**, each in its own short transaction. A writer waiting behind a batch waits milliseconds, not minutes.
- **A pause between batches** leaves room for live traffic.
- **Idempotent:** touch only rows still missing the new value. Re-running changes nothing.
- **Resumable:** save a checkpoint (the last row id) after each batch. A crash continues where it stopped.
- **Respect live writes:** a row written by the new code already has the new value. Never overwrite it with an older reading.

Discord built a custom migrator with checkpoints for exactly these reasons, and reported that it moved their message data in days rather than the months their first estimate gave.

## Verify before you switch

Counting is not enough. Every row's new shape must say the same thing as its old shape. For billions of rows, compare checksums per chunk: two systems agree if their chunk hashes agree, and when they do not, you know which chunk to look at. That is the challenge.

## When to use it, and what it costs

- Use expand and contract for any schema change on a live system: renames, splits, type changes, moving data to another table or database.
- Costs: several deploys instead of one, dual-write code that must be removed later, and a backfill to run and watch.
- Failure modes: switching reads before verification; a backfill that overwrites fresh writes with stale values; contracting too early; forgetting to remove the dual-write code.

## On a voice platform

Call records, recordings and billing data are written all day and never stop. Changing how a number, a codec or a translation setting is stored has to happen under live traffic, with every call still billed correctly.

## Read

- [How Discord stores trillions of messages](https://discord.com/blog/how-discord-stores-trillions-of-messages), Discord blog

## Files you will touch

- `apps/callhub/callhub/migrations/0008_destination_columns.sql`: step 1
- `apps/callhub/callhub/calls/store.py`: steps 2 and 5 (the write and read modes)
- `labs/08-migration/backfill.py`: steps 3 and 4
- Challenge: `chunk_checksums()` in the same file

Next: [the lab](lab.md).
