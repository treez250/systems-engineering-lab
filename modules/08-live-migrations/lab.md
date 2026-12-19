# Module 8 lab: migrate 200,000 rows while CallHub keeps writing

**Time: about 4 and a half hours in all.** Study guide 40 min, lab 2 h 45 min, challenge 40 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 2 h 58 min. Rebuild modules 0 to 7 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-08-live-migrations
```

## Stage 1. Run the baseline (10 min)

```bash
./lab reset
./lab setup
python3 labs/08-migration/seed_history.py --rows 200000
```

```text
added 200000 historical call sessions; table now has 200000 rows
```

These rows only have the old `destination` column, like years of real history.

```bash
./lab check 08
```

Everything fails: the columns do not exist yet.

- [ ] I can say which step of expand and contract I am in, and what rollback would cost there

## Stage 2. Expand and dual write (40 min)

**Step 1, expand.** Create `apps/callhub/callhub/migrations/0008_destination_columns.sql`:

```sql
ALTER TABLE call_sessions ADD COLUMN destination_type TEXT;
ALTER TABLE call_sessions ADD COLUMN destination_value TEXT;
```

Nullable, no default. In SQLite (and Postgres) that is instant: no table rewrite. CallHub applies new migration files when it starts.

**Step 2, dual write.** In `apps/callhub/callhub/calls/store.py`, the app sets `DEST_WRITE_MODE` and `DEST_READ_MODE` from `CALLHUB_DEST_WRITE` and `CALLHUB_DEST_READ`.

- Add `parse_destination()` and `compose_destination()` (same rules as in `labs/08-migration/backfill.py`).
- In `insert()`: when the write mode is `both`, also write the two new columns.
- In `to_json()`: when the read mode is `new` and the row has a type, compose the destination from the new columns. Otherwise use the old column.
- Add the new columns to `COLUMNS`.

Start CallHub writing both shapes:

```bash
CALLHUB_DEST_WRITE=both ./lab serve
```

- [ ] `test_new_columns_are_nullable` and `test_dual_write_fills_both_shapes` pass

## Stage 3. Backfill under live traffic (1 h 15 min)

Implement in `labs/08-migration/backfill.py`: `parse_destination`, `compose_destination`, `backfill_batch` and `verify`. The rules are in the docstrings. The most important one: update only rows `WHERE destination_type IS NULL`, so live writes are never overwritten and a re-run is harmless.

Then, with CallHub running (`CALLHUB_DEST_WRITE=both`), in a second terminal start traffic:

```bash
./lab load --duration 25 --concurrency 2 --mix create=6,get=3,list=1
```

And in a third, straight away, the backfill:

```bash
python3 labs/08-migration/backfill.py run --batch 500 --pause 0.05
python3 labs/08-migration/backfill.py verify
```

With the reference solution on the author's laptop:

```text
{"batches": 400, "updated": 200000, "after_rowid": 200000, "seconds": 24.78, "slowest_batch_ms": 156.0}
{"rows": 230287, "missing": 0, "mismatched": 0, "ok": true}
```

And the traffic that ran at the same time:

```text
 workers    req/s   p50 ms   p95 ms   p99 ms   max ms  statuses
       2   2014.8      0.4     2.01    10.61   565.15  {'2xx': 50415}
```

230,287 rows: the 200,000 old ones, backfilled, plus 30,287 written live with both shapes. Not one request failed.

Now crash it on purpose. Reset the checkpoint, start the backfill, and press Ctrl-C after a few seconds. Run it again: it continues from the checkpoint. Run it a third time: `"updated": 0`.

- [ ] Verify says `"ok": true`, and I saw the backfill resume after a crash

## Stage 4. Switch reads, then think about contracting (30 min)

**Step 5, switch reads.** Restart CallHub reading from the new columns:

```bash
CALLHUB_DEST_WRITE=both CALLHUB_DEST_READ=new ./lab serve
```

Every API response is unchanged, because the composed destination equals the old one. That is what `verify` proved.

**Roll back** by restarting with `CALLHUB_DEST_READ=old`. Nothing is lost: the old column is still complete.

**Step 6, contract.** Do this only on a copy:

```bash
cp var/callhub.db var/contract-test.db
sqlite3 var/contract-test.db "ALTER TABLE call_sessions DROP COLUMN destination;"
CALLHUB_DB_PATH=var/contract-test.db CALLHUB_WORKERS=0 ./lab serve --port 8081
curl -s "localhost:8081/v1/call-sessions?limit=1" -H "Authorization: Bearer chk_demo_company_local_only"
```

The old code answers `500 internal_error`; the server log says `no such column: destination`. That is what "after the contract step, rollback is a forward fix" means in practice. Delete the copy afterwards: `rm var/contract-test.db*`.

Answer in `results/08-live-migrations.md`:

1. What is the latest step at which rollback is a flag flip, and why?
2. The slowest batch took 156 ms. What did a writer that arrived during it experience? How would you make that smaller?
3. What would go wrong if `backfill_batch` updated rows without `WHERE destination_type IS NULL`?

**What this does not prove:**

- Anything about a migration between two different databases, where you cannot rely on one transaction.
- That the composed value is right for destinations you did not seed. Check the real distinct prefixes first.
- That CallHub's code no longer depends on the old column. Search the code before you contract.

- [ ] `./lab check 08` passes (except the challenge), and the results file is written

When you finish: `./lab reset` frees the space the 200,000 rows use.

## Stage 5. Save it to Git (10 min)

```bash
./lab check 08
git status
git add -A
git status
git commit -m "Module 8: live destination migration"
git push -u origin module-08-live-migrations
gh pr create --fill --base main
```

The second `git status` should list your work (the new migration file, calls/store.py, labs/08-migration/backfill.py, results/) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: find the bad chunk (40 min)

Implement `chunk_checksums(conn, chunk_size)`: split rows into rowid-ordered chunks, and for each chunk hash the old destinations and the composed new ones. Equal hashes mean that chunk matches.

Then corrupt one row and find it:

```bash
sqlite3 var/callhub.db "UPDATE call_sessions SET destination_value = destination_value || 'x' WHERE rowid = 123456;"
```

Write a short script that prints only the mismatched chunks. Explain why two databases on two continents can compare millions of rows by exchanging a few hundred hashes, and what the chunk size trades off.

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 08
git add -A
git status
git commit -m "Module 8 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
