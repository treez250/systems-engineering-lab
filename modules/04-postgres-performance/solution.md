# Module 4 reference solution

Spoilers. See it with `./lab solution 04`.

## The four indexes

```sql
-- Q1 and the keyset export
CREATE INDEX call_sessions_tenant_created ON call_sessions (tenant_id, created_at DESC, id DESC);

-- Q2: only about 1.5% of rows are active
CREATE INDEX call_sessions_active ON call_sessions (created_at)
    WHERE status IN ('queued', 'ringing', 'in_progress');

-- Q3: answered from the index alone
CREATE INDEX call_sessions_tenant_created_duration ON call_sessions (tenant_id, created_at) INCLUDE (duration_seconds);

-- Q5: prefix search
CREATE INDEX call_sessions_destination_prefix ON call_sessions (destination text_pattern_ops);

VACUUM ANALYZE call_sessions;
```

## Measured on the author's laptop (Postgres 17, 500,000 rows)

| Query | Before | After |
|---|---|---|
| Q1 dashboard | 11.39 ms, 5,648 pages | 0.09 ms, 25 pages |
| Q2 wallboard | 18.94 ms, 5,648 pages | 7.05 ms, 4,107 pages |
| Q3 billing | 12.76 ms, 5,648 pages | 0.19 ms, 11 pages |
| Q4 deep page | 44.95 ms, 5,662 pages | 37.72 ms, 100,502 pages |
| Q5 prefix search | 13.49 ms, 5,648 pages | 1.52 ms, 951 pages |
| Keyset rewrite of Q4 | | 0.09 ms, 23 pages |

Cost: 50,000 inserts took 301 ms before, 516 ms after. Index sizes 19 MB, 19 MB, 12 MB and 184 kB, against a 43 MB table.

## The three questions

1. Active calls are spread across the whole table, because the seed scattered them in time. Finding them is cheap; fetching 7,462 rows from about 4,000 different pages is not. An index that `INCLUDE`s the selected columns (`id, tenant_id, status`) would allow an index-only scan.
2. OFFSET must walk past every skipped entry. In index order that means visiting 100,000 table rows, page by page. A full scan reads each page once; the index walk visited pages over and over.
3. A defensible answer: drop the Q3 covering index first. Q1's index already serves Q3, at about 1 to 2 ms instead of 0.19 ms, and billing reports run far less often than inserts.

## Challenge

```sql
SELECT id, destination, status, created_at FROM call_sessions
WHERE tenant_id = 1 AND (created_at, id) < (now() - interval '90 days', 0)
ORDER BY created_at DESC, id DESC LIMIT 20;
```

The row comparison `(created_at, id) < (x, y)` matches the index order exactly, so Postgres starts at the right place and reads 20 entries. The client sends back the `created_at` and `id` of the last row it got. It loses the ability to jump straight to page 5,000.
