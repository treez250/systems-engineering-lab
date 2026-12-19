-- REFERENCE SOLUTION for the module 04 challenge: keyset pagination.
-- "Continue after the last row I saw" instead of "skip 100,000 rows".
-- The row comparison (created_at, id) < (x, y) matches the index order exactly.
SELECT id, destination, status, created_at FROM call_sessions
WHERE tenant_id = 1 AND (created_at, id) < (now() - interval '90 days', 0)
ORDER BY created_at DESC, id DESC LIMIT 20;
