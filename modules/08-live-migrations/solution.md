# Module 8 reference solution

Spoilers. See it with `./lab solution 08`.

## The migration file

```sql
ALTER TABLE call_sessions ADD COLUMN destination_type TEXT;
ALTER TABLE call_sessions ADD COLUMN destination_value TEXT;
```

## store.py

`insert()` parses the destination and writes both shapes when `DEST_WRITE_MODE` is `both` or `new`. `to_json()` composes the destination from the new columns when `DEST_READ_MODE` is `new` and the row has a type; otherwise it reads the old column. Falling back keeps reads safe even if a row was missed, but it can also hide an incomplete backfill. That is why you switch reads only after `verify` says ok.

## backfill.py

```python
rows = SELECT rowid, destination ... WHERE rowid > ? AND destination_type IS NULL ORDER BY rowid LIMIT ?
BEGIN IMMEDIATE
for each row: UPDATE ... SET type, value WHERE rowid = ? AND destination_type IS NULL
COMMIT
return (last rowid seen, rows updated)
```

The read happens outside the transaction, so the write lock is held only for the updates. The repeated `IS NULL` in the UPDATE covers a live write that landed between the read and the write.

## Measured

200,000 rows in 400 batches of 500, with a 50 ms pause: 24.78 s, slowest batch 156 ms. At the same time, 2 load workers made 50,415 requests at 2,014.8 per second, all successful, p99 10.61 ms, max 565 ms. Verify: 230,287 rows, 0 missing, 0 mismatched.

After dropping the old column on a copy, the old read path failed with `no such column: destination` and the API answered 500.

## The questions

1. Step 5, switch reads. The old column is still written and complete, so `CALLHUB_DEST_READ=old` restores the old behavior with nothing lost.
2. A writer that arrived during that batch waited for it, up to 156 ms. Smaller batches, or a batch size that shrinks when a batch runs slow.
3. A live write between the backfill's read and its update could be overwritten with a value parsed from a stale reading. Here the value would be the same, but in a real migration (a recalculated price, a normalized name) it would silently corrupt fresh data. Re-runs would also rewrite every row.

## Challenge

Iterate rows in rowid order; every `chunk_size` rows, close the chunk and start a new pair of sha256 hashes. Hash `rowid:value` lines, not just values, so a row moving between chunks also shows up. With 500-row chunks, one corrupted row out of 2,500 flags exactly one chunk out of five.

Chunk size trades the number of hashes exchanged against how much you must compare row by row once a chunk differs.
