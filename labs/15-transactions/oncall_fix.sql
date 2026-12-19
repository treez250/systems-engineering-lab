-- MODULE 15 CHALLENGE: keep at least one agent on call, at ANY isolation level.
--
-- The naive version reads the on-call count, then updates. Two sessions can both read "2".
-- Rewrite it so the second session has to wait for the first, and then sees the truth.
-- :'me' is the agent going off call.
--
-- Run:  python3 labs/15-transactions/oncall.py --fix labs/15-transactions/oncall_fix.sql
--
-- (Starter: the naive version, unchanged.)
SELECT count(*) FROM agents WHERE on_call;
UPDATE agents SET on_call = false WHERE name = :'me';
