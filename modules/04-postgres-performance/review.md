# Module 4 review (25 min)

## Cheat sheet

- Work is measured in pages (8 KB). `EXPLAIN (ANALYZE, BUFFERS)` shows how many.
- Seq Scan reads everything. Fine for small tables or most-rows queries; a warning sign otherwise.
- Composite index: equality columns first, then the sort or range column.
- Partial index for the few rows that matter. Covering index (`INCLUDE`) to skip the table.
- `LIKE 'abc%'` needs `text_pattern_ops` outside the C collation.
- OFFSET walks past every skipped row. Use keyset pagination.
- Every index costs disk, memory and time on every write. Measure the price.
- `ANALYZE` after big changes; `VACUUM` so index-only scans can skip the table.
- Scale path: better queries, then caching and replicas, then vertical partitioning, then sharding.

## Flashcards

<details><summary>Which index serves WHERE tenant_id = ? ORDER BY created_at DESC LIMIT 20?</summary>

`(tenant_id, created_at DESC)`, with `id` added as a tie-breaker if the order must be exact.

</details>

<details><summary>When is a partial index the right tool?</summary>

When queries only ever want a small share of rows, such as calls still in progress.

</details>

<details><summary>What does INCLUDE do?</summary>

Stores extra columns in the index, so a query that needs only those columns is answered without visiting the table.

</details>

<details><summary>Why did the index not help OFFSET 100000?</summary>

Postgres still has to walk past 100,000 entries to find row 100,001. The index only made the walk ordered.

</details>

<details><summary>What does keyset pagination send back to the server?</summary>

The sort key of the last row seen, such as (created_at, id). The next query starts right after it.

</details>

<details><summary>Why can an index make the database slower overall?</summary>

Every write must update it. Write-heavy tables with many indexes pay that on every insert.

</details>

<details><summary>What did Figma do before sharding?</summary>

Caching, read replicas, and vertical partitioning: moving groups of tables to their own databases.

</details>

## Interview questions

**1. A query is slow. Walk me through it.**
Run `EXPLAIN (ANALYZE, BUFFERS)`. Find the node with the most time and pages. Check whether row estimates match actual rows; if not, run `ANALYZE`. Then ask what the query really wants (filter, order, columns) and whether an index can deliver it in that order, or whether the query itself should change.

**2. How do you decide whether an index is worth it?**
Measure the read gain and the write cost on realistic data. Consider how often each query runs and how write-heavy the table is. Prefer one index that serves several queries.

**3. How would you paginate a large table?**
Keyset pagination on a unique, indexed sort key, such as `(created_at, id)`. Constant cost per page, stable while rows are added. You give up jumping to page N.

**4. When would you shard?**
When one machine can no longer hold the data or the write rate, and cheaper steps (better queries, caching, replicas, splitting tables across databases) are exhausted. Sharding means routing every query by a key and giving up easy cross-shard joins and transactions.

## Explain it without notes

Draw a B-tree on `(tenant_id, created_at)` with three tenants. Show how it finds tenant 2's newest five calls without looking at tenants 1 and 3.

## Write a decision record

`docs/architecture/adr-0401-call-log-indexes.md`: each index, the queries it serves, its size and write cost, and the condition under which you would revisit it.

## Portfolio write-up

```markdown
## Indexing a 500,000-row call log

**Problem.** Five product queries each read all 5,648 pages of the table.
**Approach.** (four indexes: composite, partial, covering, pattern; keyset for deep pages)
**Evidence.** (before and after plans with time and pages; sizes; insert cost)
**Tradeoffs.** (inserts about 70% slower; 50 MB of indexes)
**Next improvement.** (for example: test at 50 million rows with cold caches)
```
