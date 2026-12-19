-- MODULE 04 CHALLENGE - rewrite Q4 so page 5,000 costs the same as page 1.
--
-- Keyset pagination: instead of "skip 100,000 rows", say "continue after the
-- last row I saw". The client sends back the (created_at, id) of its last row.
--
-- Replace the query below. Keep the same columns and order. Use these two
-- placeholder values as "the last row the client saw":
--   created_at = now() - interval '90 days'
--   id         = 0
SELECT id, destination, status, created_at FROM call_sessions
WHERE tenant_id = 1 ORDER BY created_at DESC, id DESC OFFSET 100000 LIMIT 20;
