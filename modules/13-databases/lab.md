# Module 13 lab: one dataset, five kinds of database

**Time: about 5 hours in all.** Study guide 1 h, lab 3 h, challenge 30 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 4 h 43 min. Rebuild modules 0 to 12 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-13-databases
```

## Stage 1. Run the baseline (15 min)

```bash
python3 labs/13-databases/dataset.py
python3 labs/13-databases/workload.py --baseline-only
```

`dataset.py` writes `var/lab13.db`: 40,000 synthetic calls with transcripts, 5,000 phone numbers and 25,000 contacts between them, plus 20,000 sessions. About 10 MB.

The baseline answers every question from plain tables, the simple way. Note each time, and read `labs/13-databases/baseline.py` to see how each is done.

- [ ] I can say, for each of the five questions, which shape it is (look at the table in the study guide)

## Stage 2. Find where the simple way hurts (25 min)

Run the full workload. It stops at the first unfinished function, and still prints two findings:

```bash
python3 labs/13-databases/workload.py
```

On the author's laptop:

```text
Meaning vs keywords: 9,462 calls ask for money back; a keyword search for 'refund' finds 3,804 of them (40%).

Rows vs columns: answering 'minutes per queue per day' reads 0.81 MB stored row by row (every column,
transcripts included), or 0.25 MB stored column by column (only queue, created_at, duration): 3.2x less.
```

A keyword search misses 60% of the people asking for their money back. They said "money back" or "reimburse". That is the problem vector search solves.

Before writing code, open the [field guide](field-guide.md) and write down, for CallHub: which kind of store you would use for each question, and its Azure service.

```bash
./lab check 13
```

- [ ] My table of question, store type and Azure service is written down

## Stage 3. Build each store (1 h 40 min)

All in `labs/13-databases/stores.py`. Run `./lab check 13` after each.

1. **Search index.** `build_search_index` creates an SQLite FTS5 table over the transcripts (the hint is in the docstring). `search` queries it with `MATCH`. Quote each word, so a user's text can never become query syntax: the same lesson as SQL injection.
2. **Graph query.** `within_hops` in one `WITH RECURSIVE` query: start with the number at depth 0, then repeatedly join `contacts` while depth is below the limit. Use `UNION`, not `UNION ALL`, so the walk does not repeat itself.
3. **Rollup.** `build_rollup` creates `minutes_rollup` with one row per queue per day. `minutes_by_queue` reads only that table.
4. **Cache.** `TTLCache` with an `OrderedDict`: store `(value, expires_at)`; on `get`, drop expired entries; move hits to the end; on `set`, evict from the front past `max_items`.
5. **Vector search.** `embed` averages the toy concept vectors of known words and scales to length 1. `cosine` is the dot product divided by both lengths. `top_k` ranks every document.

Stuck for more than 30 minutes? `./lab solution 13` shows the reference as a diff.

- [ ] `StoreTest` and `CacheTest` pass

## Stage 4. Measure and explain (30 min)

```bash
python3 labs/13-databases/workload.py
```

With the reference solution:

```text
question                                    relational ms   yours ms  speedup  same answer
search: transcripts with refund AND cancel           5.94       0.22      27x  yes
graph: numbers within 4 contacts                     1.03       0.80       1x  yes
analytics: minutes per queue per day                 8.88       0.09     103x  yes
key-value: 1,000 session lookups                     5.46       0.17      33x  yes

Graph: the relational way sent 139 queries; yours sent 1. With a database server 0.5 ms away,
each query adds a round trip: 70 ms of waiting versus 0.5 ms.
Vector top 50 for 'customer wants their money back': 50 ask for money back; 50 never say 'refund'.
```

Answer in `results/13-databases.md`:

1. The graph speedup is 1x on your laptop. Why is it still the biggest real-world win of the five?
2. The rollup is 100 times faster. What does it cost, and what happens when a call from yesterday is updated?
3. Which of these stores are derived (can be rebuilt from `calls`) and which would be a source of truth?
4. For CallHub on Azure today, which of these would you actually add, and which would you keep inside PostgreSQL? Use the field guide.

**What this does not prove:**

- Anything about scale: 40,000 rows fit in memory. The differences grow with data, and so do the costs.
- That the toy embeddings behave like a real model. A real one understands far more, but the idea (nearest vectors) is the same.
- Operating costs: each extra store is another thing to run.

When you finish, delete the dataset: `./lab reset` removes `var/`.

- [ ] Results file written, with my store-per-question table from stage 2 next to what I would really choose now

## Stage 5. Save it to Git (10 min)

```bash
./lab check 13
git status
git add -A
git status
git commit -m "Module 13: five kinds of database"
git push -u origin module-13-databases
gh pr create --fill --base main
```

The second `git status` should list your work (labs/13-databases/stores.py, results/13-databases.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: hybrid search (30 min)

Keyword search is precise about words; vector search understands meaning. Azure AI Search and others combine them with **reciprocal rank fusion**: each result scores `1 / (k + rank)` in each list it appears in, and the scores add up.

Implement `reciprocal_rank_fusion(rankings, k=60)`. Then build a hybrid search for "refund cancel": fuse `search(...)` results (ranked by id, or by FTS5's `bm25()` if you want real ranking) with `top_k(...)`. Which calls rise to the top, and why?

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 13
git add -A
git status
git commit -m "Module 13 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
