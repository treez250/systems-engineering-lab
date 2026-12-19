-- REFERENCE SOLUTION for module 04. Explanation: modules/04-postgres-performance/solution.md
-- Four indexes serve all five queries.

-- Q1 (dashboard) and Q4/keyset (export): equality on tenant, then newest first.
-- id is the tie-breaker, so two calls with the same timestamp still have a fixed order.
CREATE INDEX IF NOT EXISTS call_sessions_tenant_created
    ON call_sessions (tenant_id, created_at DESC, id DESC);

-- Q2 (wallboard): only about 3% of rows are active, so index only those.
-- The index stays tiny, and completed calls never touch it.
CREATE INDEX IF NOT EXISTS call_sessions_active
    ON call_sessions (created_at)
    WHERE status IN ('queued', 'ringing', 'in_progress');

-- Q3 (billing): same leading columns as Q1, plus the summed column, so the
-- query is answered from the index alone (an Index Only Scan).
-- Q1's index could serve Q3 too, but it would have to visit the table for
-- duration_seconds. Measure both before you decide this one is worth its cost.
CREATE INDEX IF NOT EXISTS call_sessions_tenant_created_duration
    ON call_sessions (tenant_id, created_at) INCLUDE (duration_seconds);

-- Q5 (prefix search): text_pattern_ops compares byte by byte, which LIKE 'prefix%' needs
-- when the database collation is not C.
CREATE INDEX IF NOT EXISTS call_sessions_destination_prefix
    ON call_sessions (destination text_pattern_ops);

-- New indexes need fresh statistics, or the planner may not trust them yet.
VACUUM ANALYZE call_sessions;
