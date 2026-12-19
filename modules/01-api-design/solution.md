# Module 1 reference solution

Spoilers. Try the lab first.

See the code with `./lab solution 01`. Apply it with `./lab solution 01 --apply` (commit your own work first).

## How `run()` works

```text
no key            -> one transaction: operation(conn)
phase 1 (short)   -> find (tenant, key)
                     expired          -> delete, treat as new
                     other fingerprint-> 400 idempotency_key_reused
                     completed        -> replay saved status + body
                     in progress, new -> 409 idempotency_key_in_use, Retry-After: 1
                     in progress, old -> take over (update locked_at)
                     missing          -> insert in_progress
phase 2 (one txn) -> response = operation(conn); save it on the key; commit
on any failure    -> delete the in_progress row, re-raise
```

## Why it is correct

- **No duplicates.** Phase 1 runs under `BEGIN IMMEDIATE`, so claims are serialized. Only one request can insert the row. Everyone else sees it.
- **No half-done work.** The call, its event, and the saved response commit together.
- **No stuck keys.** A failure deletes the claim. A crash leaves a claim with an old `locked_at`, which the next request takes over after 30 seconds.
- **Survives restarts.** Everything lives in SQLite.

## Measured

On the author's laptop, 20 racing requests with one key gave 1 created, 6 replayed, 13 got 409. One call session existed afterwards. The lost-response retry was replayed. All 16 module 1 checks pass.

## Other designs, and why not here

| Design | Works when | Weak spot |
|---|---|---|
| One transaction for claim and work | The work is local and fast, as in CallHub | Holds the write lock during the work; cannot cover outside calls |
| Unique constraint on the resource, catch the conflict | One resource per key | No saved response to replay; harder for multi-step operations |
| Redis `SET NX` with a TTL | Very high request rates | Not atomic with your database writes, so a crash can split them |
| Wait-and-replay instead of 409 | Clients that cannot handle 409 | Threads wait on other threads; needs a timeout anyway |
| Postgres `INSERT ... ON CONFLICT DO NOTHING RETURNING` | Several servers, one Postgres | Same two-phase logic, different locking details |

Brandur Leach's article (linked in the study guide) goes further: "atomic phases" with recovery points, for work that calls other systems between steps.

## Limits of this solution

- An in-flight duplicate gets 409, not the answer. The client must retry.
- Failed requests are not saved, so a retry after a 4xx runs again. That is fine here because CallHub's 4xx errors are deterministic.
- It stores the whole response body for 24 hours. At high volume, store only the resource id and re-render.

## Challenge: versions

`calls/versions.py` keeps a list of `(date, change)`. A response is built in the base shape, then every change up to the client's date runs in order. Adding a version is adding one function. The API version is part of the idempotency fingerprint, so the same key under two versions is rejected as a different request.

Webhooks are the open question. Stripe renders each event in the account's pinned API version, and lets the account upgrade the pin. CallHub stores events in the base shape, so it could render them per tenant at delivery time.
