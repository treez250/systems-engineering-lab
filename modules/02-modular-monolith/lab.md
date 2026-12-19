# Module 2 lab: find the boundary violations, then remove them

## Stage 1. Run the baseline

```bash
python3 tools/archcheck.py
```

```text
0 boundary violation(s)
```

That looks great. It is wrong. The checker's `find_violations()` is a stub that finds nothing. A gate that checks nothing passes for the wrong reason. Keep that in mind for every green check you ever see.

Look at the rules:

```bash
cat apps/callhub/architecture.json
```

Now look at how the modules really connect:

```bash
grep -rn "^from \.\." apps/callhub/callhub/calls apps/callhub/callhub/billing
```

- [ ] I can say, for each module, which modules it may import

## Stage 2. Trigger the problem

```bash
./lab check 02
```

The checker tests use a small fake package (`shop`) with four planted violations. Yours finds none, so they fail. One test, `test_the_checker_really_scans_callhub`, already passes: it proves the helper `imports_in()` sees over 40 imports in CallHub.

- [ ] I read the four planted violations in `tests/module02/test_boundaries.py` and know why each is wrong

## Stage 3. Implement the checker, then fix CallHub

**Part A: the checker.** Open `tools/archcheck.py`. `imports_in()` is done: it gives `(line, "callhub.calls.store")` for every import, with relative imports resolved. Write `find_violations()`:

1. Walk every `.py` file under the package root.
2. Skip files listed in `root_files` (they are the composition root).
3. The importer is the first folder name.
4. For each import of `<package>.<target>...` where target is not the importer:
   - target not in the importer's `may_import`: a `forbidden` violation
   - otherwise, if target is not in `open_modules` and the third part is not `public`: a `private` violation
5. Return the violations sorted by file, line, imported name.

Run it on CallHub:

```bash
python3 tools/archcheck.py
```

Expected:

```text
billing/usage.py:7: forbidden: callhub.calls.store (billing may not depend on calls)
calls/service.py:10: forbidden: callhub.billing.public (calls may not depend on billing)
2 boundary violation(s)
```

**Part B: the fix.**

1. In `calls/service.py`, delete the billing import. Where the call completes, publish an event instead:
   `app.events.publish(conn, "call_session.completed", {"tenant_id": ..., "call_session_id": ..., "duration_seconds": ...})`
2. In `billing/public.py`, inside `register_routes(app)`, subscribe a function that calls `record_usage(...)`.
3. In `billing/usage.py`, count calls from `usage_records` (billing's own table), not from `call_sessions`.

- [ ] `python3 tools/archcheck.py` prints `0 boundary violation(s)` for the right reason

## Stage 4. Measure and explain

```bash
./lab check 02
./lab test
```

The usage tests prove behavior did not change: a completed 61-second call still produces one usage record of 61 seconds, in the same transaction.

Try to break it on purpose. Add `from ..calls import store` to any file in `tenants/` and run the checker. Then delete the line.

**What this does not prove:**

- That the boundaries are the right ones. A checker enforces whatever you wrote.
- That `public.py` files are small. A module can re-export everything and still pass.
- Anything about runtime coupling. Billing still runs inside the calls transaction.

- [ ] The checker caught the planted import, and I removed it
- [ ] I wrote `results/02-modular-monolith.md`

## Challenge: an analytics module that only listens

Less help. Tests: `tests/module02/test_analytics_challenge.py`.

Add `callhub/analytics/` that counts calls per queue per hour, per tenant, and serves `GET /v1/analytics/queues`:

```json
{"object": "list", "data": [{"queue": "support", "calls": 2}, {"queue": "emea", "calls": 1}], "has_more": false}
```

Rules:

- It learns about calls only from a `call_session.created` event. It never reads call tables.
- Declare it in `architecture.json` with `"may_import": ["platform"]`.
- It owns its own table, created in a new migration file (`migrations/0002_analytics.sql`).

Then write one paragraph: what would you change to move analytics into a separate service, and what new failures would that bring?

Next: [review](review.md).
