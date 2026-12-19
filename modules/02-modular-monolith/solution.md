# Module 2 reference solution

Spoilers. See it with `./lab solution 02`.

## The checker

`find_violations()` is about 25 lines. For each file outside the composition root, it takes the first folder as the importer, then checks each import of `callhub.<target>`:

```python
if target not in allowed:                      -> "forbidden"
elif target not in open_modules and parts[2] != "public":  -> "private"
```

An undeclared module has an empty `may_import`, so anything it imports is forbidden, and nothing may import it. New modules must be declared before they can be used.

On the starter it reports exactly two problems: `billing/usage.py:7` and `calls/service.py:10`.

## The fix

- `calls/service.py` publishes `call_session.completed` (and, for the challenge, `call_session.created`) on `app.events`. The billing import is gone.
- `billing/public.py` subscribes `on_call_completed`, which calls `record_usage()`.
- `billing/usage.py` counts calls with `COUNT(*)` over `usage_records`. It no longer touches `call_sessions`.

Behavior is unchanged: the usage record is still written in the same transaction as the completed call.

## The challenge

`analytics/public.py` subscribes to `call_session.created` and upserts into `analytics_queue_hourly` (`ON CONFLICT ... DO UPDATE SET calls = calls + 1`). `GET /v1/analytics/queues` sums per queue for the caller's tenant only. `architecture.json` declares `analytics` with `may_import: ["platform"]`, and `app.py` registers it.

To move it into its own service: replace the in-process subscription with a consumer of the `events` table (or a queue), give it its own database, and make the handler idempotent by event id, because delivery becomes at-least-once. That brings lag (counts are seconds behind), a new deploy, and a new way to fail.

## Alternatives

- **import-linter** (a Python tool) does the same job with more features. Writing your own shows you understand it; in a real team, use the tool.
- **Packages per module** (separate `pyproject.toml` each) make boundaries physical, at the cost of more packaging work.
- **Ports and adapters:** billing defines an interface, calls implements it. More ceremony, and still a compile-time link.
