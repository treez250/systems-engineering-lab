# Module 13 reference solution

Spoilers. See it with `./lab solution 13`.

## The five stores

```sql
-- search
CREATE VIRTUAL TABLE call_search USING fts5(transcript, content='calls', content_rowid='id');
INSERT INTO call_search(call_search) VALUES ('rebuild');
SELECT rowid FROM call_search WHERE call_search MATCH '"refund" AND "cancel"';

-- graph
WITH RECURSIVE reach(number, depth) AS (
    SELECT :start, 0
    UNION
    SELECT c.b, r.depth + 1 FROM contacts c JOIN reach r ON c.a = r.number WHERE r.depth < :hops
)
SELECT DISTINCT number FROM reach WHERE number <> :start;

-- rollup
CREATE TABLE minutes_rollup AS
SELECT queue, (created_at - :start) / 86400 AS day, SUM(duration_seconds) / 60.0 AS minutes
FROM calls WHERE created_at >= :start GROUP BY queue, day;
```

`content='calls'` makes FTS5 an external-content index: it stores the index, not a second copy of the text. That is exactly a derived store.

`TTLCache` keeps `OrderedDict[key] = (value, expires_at)`: lazy expiry on read (as Redis does), `move_to_end` on every hit, and `popitem(last=False)` to evict the least recently used.

`embed` lower-cases, keeps known words, averages their concept vectors and normalises; `top_k` sorts by negative cosine, then id.

## Measured on the author's laptop (40,000 calls)

| Question | Relational | Store | |
|---|---|---|---|
| search refund AND cancel | 5.94 ms | 0.22 ms | 27x, same 194 calls |
| graph, 4 hops | 1.03 ms, 139 queries | 0.80 ms, 1 query | 641 numbers |
| minutes per queue per day | 8.88 ms | 0.09 ms | 103x |
| 1,000 session lookups | 5.46 ms | 0.17 ms | 33x |

Keyword search for "refund" found 3,804 of the 9,462 calls asking for money back (40%). The vector top 50 were all money-back calls, none containing the word "refund".

## The questions

1. In-process SQLite has no network. A real database server adds a round trip per query: 139 queries at 0.5 ms is about 70 ms, versus one round trip. Over the internet it would be seconds.
2. It costs a second copy of the numbers, and work to keep it current. A late update to yesterday's call makes the rollup wrong until it is recomputed: real time-series databases update rollups incrementally or recompute recent windows.
3. Derived: the search index, the rollup, the cache, the embeddings. Source of truth: `calls` (and `contacts`).
4. A reasonable answer: keep calls, billing, rollups and the graph query in Azure Database for PostgreSQL (with pgvector for similar calls); add Azure Managed Redis for live call state and rate limits; add Azure AI Search when transcript search needs ranking, typo tolerance and hybrid search; send metrics to Azure Data Explorer or Log Analytics.

## Challenge

```python
for ranking in rankings:
    for rank, doc_id in enumerate(ranking, start=1):
        scores[doc_id] += 1 / (k + rank)
```

Calls that appear in both lists rise to the top: they contain the exact words and also mean "money back". `k = 60` keeps any single list from dominating with its first few results.
