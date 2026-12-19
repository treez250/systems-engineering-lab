-- The five queries the product runs. Each line starting with "-- Q" names the next query.
-- labs/04-postgres/explain.py runs them with EXPLAIN (ANALYZE, BUFFERS).

-- Q1 dashboard: one tenant's 20 most recent calls
SELECT id, destination, status, created_at FROM call_sessions
WHERE tenant_id = 42 ORDER BY created_at DESC LIMIT 20;

-- Q2 live wallboard: every call that is still active, across all tenants
SELECT id, tenant_id, status, created_at FROM call_sessions
WHERE status IN ('queued', 'ringing', 'in_progress') ORDER BY created_at;

-- Q3 billing: one tenant's minutes per day for the last 30 days
SELECT date_trunc('day', created_at) AS day, sum(duration_seconds) / 60 AS minutes
FROM call_sessions
WHERE tenant_id = 7 AND created_at >= now() - interval '30 days'
GROUP BY 1 ORDER BY 1;

-- Q4 export: page 5,000 of the big tenant's history, 20 rows a page
SELECT id, destination, status, created_at FROM call_sessions
WHERE tenant_id = 1 ORDER BY created_at DESC, id DESC OFFSET 100000 LIMIT 20;

-- Q5 support search: calls to numbers starting +4420 (London)
SELECT id, tenant_id, destination, created_at FROM call_sessions
WHERE destination LIKE '+4420%' ORDER BY created_at DESC LIMIT 50;
