# Module 4 lab: make five slow queries fast, and count the cost

You need Postgres 17. The easiest way is Docker. The database uses about 150 MB of disk; stage 5 deletes it.

**Time: about 4 and a half hours in all.** Study guide 45 min, lab 2 h 30 min, challenge 45 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 1 h 23 min. Rebuild modules 0 to 3 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-04-postgres-performance
```

## Stage 1. Run the baseline (25 min)

Start Postgres (port 55432, so it will not clash with another Postgres on your machine):

```bash
docker compose -f labs/04-postgres/docker-compose.yml up -d
```

`labs/04-postgres/psql.sh` runs SQL against that database. It uses your own `psql` if you have one, and the one inside the container if you do not. Always feed it files on standard input (`<`), so both ways work.

Create the table and load 500,000 synthetic calls (about 2 seconds):

```bash
labs/04-postgres/psql.sh < labs/04-postgres/schema.sql
labs/04-postgres/psql.sh -v rows=500000 < labs/04-postgres/seed.sql
```

The last lines show what you loaded. With the fixed random seed, you should see:

```text
 calls  | big_tenant_calls | active_calls
--------+------------------+--------------
 500000 |           149649 |         7462
```

Now time the five product queries in `labs/04-postgres/queries.sql`:

```bash
python3 labs/04-postgres/explain.py --label before
```

On the author's laptop:

```text
query          ms    pages  plan
Q1          11.39     5648  Limit > Gather Merge > Sort > Seq Scan (call_sessions)
Q2          18.94     5648  Gather Merge > Sort > Seq Scan (call_sessions)
Q3          12.76     5648  Aggregate > Gather Merge > Aggregate > Sort > Seq Scan (call_sessions)
Q4          44.95     5662  Limit > Gather Merge > Sort > Seq Scan (call_sessions)
Q5          13.49     5648  Limit > Gather Merge > Sort > Seq Scan (call_sessions)
```

Every query reads all 5,648 pages. "Gather Merge" means Postgres split the scan across parallel workers: it is working hard, not smart.

- [ ] Full plans are saved in `results/04-postgres/before/`

## Stage 2. Read the problem (20 min)

Open `results/04-postgres/before/Q1.txt`. Find the line `Rows Removed by Filter`. Q1 wants 20 rows. How many did it throw away?

For each query, write down in one line: which rows does it want, and in what order?

```bash
./lab check 04
```

The checks fail: every query reads the whole table.

- [ ] I wrote one line per query: filter, order, columns read

## Stage 3. Add indexes (1 h)

Write your indexes in `labs/04-postgres/fixes.sql`. The rules:

- Serve all five queries with **at most four** indexes. Every index slows every insert.
- Q2 must use a partial index.
- Q3 must be answered from the index alone (Index Only Scan).
- Put a comment above each index naming the queries it serves.

End the file with `VACUUM ANALYZE call_sessions;` so the planner has fresh statistics, and so index-only scans can skip the table.

Apply and check:

```bash
labs/04-postgres/psql.sh < labs/04-postgres/fixes.sql
./lab check 04
```

To start over: run `schema.sql` and `seed.sql` again.

- [ ] `IndexTest` passes

## Stage 4. Measure and explain (30 min)

```bash
python3 labs/04-postgres/explain.py --label after
labs/04-postgres/psql.sh < labs/04-postgres/costs.sql
```

The reference indexes gave this on the author's laptop:

```text
query          ms    pages  plan
Q1           0.09       25  Limit > Index Scan (call_sessions_tenant_created)
Q2           7.05     4107  Sort > Bitmap Heap Scan (call_sessions) > Bitmap Index Scan (call_sessions_active)
Q3           0.19       11  Aggregate > Sort > Index Only Scan (call_sessions_tenant_created_duration)
Q4          37.72   100502  Limit > Index Scan (call_sessions_tenant_created)
Q5           1.52      951  Limit > Sort > Index Scan (call_sessions_destination_prefix)
```

Postgres may choose a different one of your indexes for Q1 than shown here (a second run on the same laptop used the covering index). Either serves it.

And the price: four indexes of 19 MB, 19 MB, 12 MB and 184 kB next to a 43 MB table. Inserting 50,000 rows took 301 ms before and 516 ms after.

Explain in your results file:

1. Q2 still touched 4,107 pages for 7,462 rows. Why so many? (Where are active calls stored in the table?) What would reduce it?
2. Q4 got *worse* in pages: 5,662 to 100,502. Why did the index not help OFFSET?
3. Was each index worth its insert cost? Which one would you drop first, and what would that query cost then?

**What this does not prove:**

- Anything about cold caches. Runs 2 and 3 read from memory. Restart Postgres and run once to see disk reads.
- Behavior at 50 million rows, where the table no longer fits in memory.
- Write cost under concurrency. One transaction of 50,000 inserts is not 500 clients inserting.

- [ ] I saved `results/04-postgres/after/` and wrote `results/04-postgres.md`

## Stage 5. Clean up (5 min)

```bash
docker compose -f labs/04-postgres/docker-compose.yml down -v
```

`-v` deletes the data volume. Without it, the 150 MB stays on your disk.

## Stage 6. Save it to Git (10 min)

```bash
./lab check 04
git status
git add -A
git status
git commit -m "Module 4: indexes for the call log"
git push -u origin module-04-postgres-performance
gh pr create --fill --base main
```

The second `git status` should list your work (labs/04-postgres/fixes.sql, results/04-postgres/ and results/04-postgres.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: page 5,000 at the speed of page 1 (45 min)

Q4 exports a big customer's history 20 rows at a time. Page 5,000 uses `OFFSET 100000`.

Rewrite it in `labs/04-postgres/keyset.sql` as keyset pagination: "the 20 rows after the last one I saw". Use the placeholder last row given in the file. Check:

```bash
python3 labs/04-postgres/explain.py --file labs/04-postgres/keyset.sql
./lab check 04
```

The checks want no OFFSET, no Seq Scan, under 100 pages touched, and exactly 20 rows. Then answer: what does a client have to send back to get the next page? What does it lose compared with page numbers?

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 04
git add -A
git status
git commit -m "Module 4 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
