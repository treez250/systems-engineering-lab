-- What do your indexes cost? Storage, and time on every insert.
\echo 'Sizes'
SELECT 'table' AS what, pg_size_pretty(pg_relation_size('call_sessions')) AS size
UNION ALL
SELECT 'index ' || indexrelname, pg_size_pretty(pg_relation_size(indexrelid))
FROM pg_stat_user_indexes WHERE relname = 'call_sessions';

\echo 'Insert 50,000 rows and time it (rolled back afterwards, so nothing is kept)'
\timing on
BEGIN;
INSERT INTO call_sessions (tenant_id, destination, routed_queue, status, created_at, duration_seconds)
SELECT 1 + (n % 200), '+1555' || (1000000 + n), 'general', 'completed', now(), 60
FROM generate_series(1, 50000) AS n;
ROLLBACK;
\timing off
