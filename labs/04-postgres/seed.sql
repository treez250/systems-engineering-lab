-- Synthetic call records. No real people, numbers or customers.
-- Run with:  labs/04-postgres/psql.sh -v rows=500000 < labs/04-postgres/seed.sql
-- Shape: 200 tenants; tenant 1 is a big customer with about 30% of all calls;
-- 180 days of history; about 3% of calls are still active.
\if :{?rows}
\else
  \set rows 500000
\endif

SELECT setseed(0.42);

INSERT INTO tenants (id, name)
SELECT n, 'tenant ' || n FROM generate_series(1, 200) AS n;

INSERT INTO call_sessions (tenant_id, destination, routed_queue, status, created_at, duration_seconds)
SELECT
    CASE WHEN r1 < 0.30 THEN 1 ELSE 2 + floor(r2 * 199)::int END,
    CASE
        WHEN r3 < 0.60 THEN '+1' || (2000000000 + floor(r4 * 7999999999))::bigint
        WHEN r3 < 0.75 THEN '+44' || (2000000000 + floor(r4 * 7999999999))::bigint
        WHEN r3 < 0.90 THEN 'queue:' || (ARRAY['sales', 'support', 'billing', 'returns'])[1 + floor(r4 * 4)::int]
        ELSE 'sip:agent' || floor(r4 * 5000)::int || '@pbx.example'
    END,
    (ARRAY['general', 'support', 'emea', 'direct'])[1 + floor(r5 * 4)::int],
    CASE
        WHEN age_days < 0.02 AND r5 < 0.5 THEN (ARRAY['queued', 'ringing', 'in_progress'])[1 + floor(r6 * 3)::int]
        WHEN r6 < 0.85 THEN 'completed'
        WHEN r6 < 0.92 THEN 'failed'
        ELSE 'canceled'
    END,
    now() - make_interval(secs => age_days * 86400),
    CASE WHEN r6 < 0.85 THEN floor(r7 * 900)::int END
FROM (
    SELECT random() AS r1, random() AS r2, random() AS r3, random() AS r4, random() AS r5,
           random() AS r6, random() AS r7,
           CASE WHEN random() < 0.03 THEN random() * 0.01 ELSE random() * 180 END AS age_days
    FROM generate_series(1, :rows)
) AS g;

ANALYZE;
SELECT count(*) AS calls,
       count(*) FILTER (WHERE tenant_id = 1) AS big_tenant_calls,
       count(*) FILTER (WHERE status IN ('queued', 'ringing', 'in_progress')) AS active_calls
FROM call_sessions;
