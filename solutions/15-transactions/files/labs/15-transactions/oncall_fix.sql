-- REFERENCE SOLUTION for the module 15 challenge.
-- Lock every on-call row first. The second session blocks here until the first commits,
-- then re-reads and sees only one agent left (READ COMMITTED), or is told to retry
-- (REPEATABLE READ and SERIALIZABLE).
SELECT count(*) FROM (SELECT name FROM agents WHERE on_call FOR UPDATE) AS locked;
UPDATE agents SET on_call = false WHERE name = :'me' AND (SELECT count(*) FROM agents WHERE on_call) > 1;
