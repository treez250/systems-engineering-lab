# Module 4. Postgres performance: plans, indexes and their price

Inspired by Figma's public writing on scaling its Postgres databases.
Time: about 4 and a half hours in all (study guide 45 min, lab 2 h 30 min, challenge 45 min, review 25 min). You build: four indexes that serve five real queries, with before-and-after plans and the write cost. Challenge: keyset pagination.

![Indexes](diagram.svg)

## The problem, as a story

The call log has half a million rows. Every dashboard load reads all of them to show one customer's latest 20 calls. It still takes only 11 ms, so nobody notices.

At 50 million rows it would take a second, and it would read the whole table into memory each time, pushing out everything else. The fix is cheap now and painful later.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Page | Postgres stores tables in 8 KB pages. Work is roughly "pages touched" |
| Seq Scan | Read every page of the table |
| Index Scan | Walk a B-tree to the matching rows, then fetch those rows from the table |
| Bitmap scan | Collect matching row locations from an index first, then read their pages in order |
| Index Only Scan | Answer from the index alone, without visiting the table |
| Composite index | An index on several columns, in order: `(tenant_id, created_at)` |
| Partial index | An index on only some rows: `... WHERE status IN ('queued', 'ringing')` |
| Covering index | An index that also stores extra columns: `INCLUDE (duration_seconds)` |
| EXPLAIN ANALYZE | Run the query and show the plan, with real times and row counts |
| BUFFERS | Show how many pages the query touched, from memory (hit) or disk (read) |

## How to read a plan

```text
Limit  (actual time=0.03..0.08 rows=20)
  ->  Index Scan using call_sessions_tenant_created on call_sessions
        Index Cond: (tenant_id = 42)
        Buffers: shared hit=25
```

Read from the inside out. The index finds tenant 42's rows already in time order. The scan stops after 20. It touched 25 pages. Before the index, the same query touched 5,648.

## Rules for choosing an index

- Equality columns first, then the range or sort column: `(tenant_id, created_at)` serves `WHERE tenant_id = ? ORDER BY created_at DESC`.
- If only a small share of rows ever matters (active calls), index only those with a partial index.
- If a query reads only a few columns, `INCLUDE` them so Postgres never visits the table.
- `LIKE 'prefix%'` needs `text_pattern_ops` unless the database uses the C collation.
- No index makes `OFFSET 100000` cheap. Postgres must still walk past 100,000 rows. Change the query instead.

## What an index costs

Every insert and update must also update every index. Indexes take disk and memory. In this lab, four indexes made 50,000 inserts take 516 ms instead of 301 ms, and added about 50 MB next to a 43 MB table. That is often a good trade. It is never free, so measure it.

## When one database is not enough

Figma's path, in order:

1. Make queries efficient (this module).
2. Add caching and read replicas, so reads leave the primary.
3. **Vertical partitioning:** move groups of related tables into their own databases.
4. **Horizontal sharding:** split one huge table across many databases by a key, behind a query router.

Figma reported that the first table took about nine months to shard. Each step is far more complex than the one before. So do the cheap steps first, and measure when they run out.

Also worth knowing:

- **Connection pooling.** Each Postgres connection is a process with its own memory. A pooler such as PgBouncer lets thousands of clients share a few dozen connections.
- **Table partitioning.** One logical table stored as many smaller ones, usually by time. Dropping last year's partition is instant; deleting its rows is not.

## On a voice platform

Call logs, recordings metadata and billing records grow forever, and every customer dashboard filters by customer and time. That is exactly the `(tenant_id, created_at)` pattern. Live wallboards only care about the few calls in progress: a partial index.

## Read

- [How Figma's databases team lived to tell the scale](https://www.figma.com/blog/how-figmas-databases-team-lived-to-tell-the-scale/), Figma blog
- [The growing pains of database architecture](https://www.figma.com/blog/how-figma-scaled-to-multiple-databases/), Figma blog (the vertical partitioning step)
- The PostgreSQL manual chapters on indexes and on using EXPLAIN, at postgresql.org/docs

## Files you will touch

- `labs/04-postgres/fixes.sql`: your indexes
- `labs/04-postgres/keyset.sql`: the challenge
- `results/04-postgres/`: plans before and after

Next: [the lab](lab.md).
