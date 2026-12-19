# Module 1 lab: make call creation safe to retry

You will see a retry create duplicate calls, fix it, and prove the fix.
Use two terminals. Terminal 1 runs CallHub. Terminal 2 runs everything else.

**Time: about 5 hours in all.** Study guide 50 min, lab 2 h 40 min, challenge 1 h, review 30 min. Each stage below shows its own time.

**Warm-up first:** about 8 min. Rebuild modules 0 to 0 from memory before you start: follow [the warm-up](warmup.md).


## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-01-api-design
```

## Stage 1. Run the baseline (15 min)

Terminal 1:

```bash
./lab doctor
./lab setup
./lab serve
```

You should see `CallHub listening on http://127.0.0.1:8080`.

Terminal 2, create a call:

```bash
curl -s -X POST http://127.0.0.1:8080/v1/call-sessions \
  -H "Authorization: Bearer chk_demo_company_local_only" \
  -H "Content-Type: application/json" \
  -d '{"destination": "queue:demo-queue"}'
```

You get a `call_session` with `"status": "queued"`. Within a second the dialer moves it to `ringing`. Fetch it again with `GET /v1/call-sessions/<id>` to see that.

Now try to act as another customer:

```bash
curl -s -X POST http://127.0.0.1:8080/v1/call-sessions \
  -H "Authorization: Bearer chk_demo_company_local_only" \
  -H "Content-Type: application/json" \
  -d '{"destination": "queue:demo-queue", "tenant_id": "other-company"}'
```

You get `400 parameter_unknown` with `"param": "tenant_id"`. The tenant always comes from the key.

- [ ] I created a call and watched it move from queued to ringing
- [ ] I saw the error shape: type, code, param, message, request_id

## Stage 2. Trigger the problem (15 min)

Send 20 identical requests at once, all with the same `Idempotency-Key`:

```bash
python3 labs/01-api/race.py
```

On the starter you will see something like:

```text
20 requests with Idempotency-Key race-850237b1 in 80 ms
  201 created                      20
call sessions that now exist for this key: 20
UNSAFE: a retry created duplicates.
```

Now lose a response on purpose, then retry the way a careful client would:

```bash
python3 labs/01-api/lost_response.py
```

```text
1. sent a create request and hung up before the answer arrived
2. retried with the same key: HTTP 201
call sessions that exist for this key: 2
UNSAFE: the retry created a second call.
```

The key is sent, but nobody reads it. Run the checks to see every rule that fails:

```bash
./lab check 01
```

About half the checks fail. Each test name states one rule, such as
`test_reusing_a_key_with_different_parameters_is_rejected`.

- [ ] race.py showed 20 call sessions for one key
- [ ] lost_response.py showed 2 call sessions for one key

## Stage 3. Implement idempotency (1 h 30 min)

Open `apps/callhub/callhub/platform/idempotency.py`. Read the contract at the top. Replace the body of `run()`. Keep its signature.

The table already exists. See `idempotency_keys` in `migrations/0001_init.sql`.

Build it in this order. Run `./lab check 01` after each step.

1. **No key:** run the operation in one transaction, as the starter does.
2. **Phase 1, claim:** in `db.transaction()`, look up `(tenant_id, key)`.
   - Expired row: delete it and carry on as if there were none.
   - No row: insert one with `status = 'in_progress'`, `locked_at = now`, `expires_at = now + ttl_seconds`.
   - Different `request_hash`: raise `ApiError(400, "idempotency_error", "idempotency_key_reused", ...)`.
   - `completed`: return `Response(saved status, saved body, {"Idempotent-Replayed": "true"})`.
   - `in_progress` claimed less than `LOCK_TIMEOUT_SECONDS` ago: raise a 409 with `headers={"Retry-After": "1"}`.
   - `in_progress` and older: the claimant died. Update `locked_at` and carry on.
3. **Phase 2, work:** in a *second* `db.transaction()`, call `operation(conn)`, then update the key row to `completed` with the response's status and JSON body. Return the response.
4. **Failure:** wrap phase 2 in `try/except BaseException`. On failure, delete the `in_progress` row in a new transaction, then re-raise.

Hints, if you are stuck:

- `json.dumps(response.body, sort_keys=True)` to store; `json.loads(...)` to replay.
- `clock.now()` instead of `time.time()`, so the expiry test can move time forward.
- Phase 1 must commit before phase 2 starts. Two separate `with` blocks.

Stuck for more than 30 minutes? Compare with the reference: `./lab solution 01`. It shows a diff and changes nothing.

- [ ] Every test in `test_idempotency.py` passes

## Stage 4. Measure and explain (30 min)

Restart CallHub (Ctrl-C, then `./lab serve`) so it runs your code. Then:

```bash
python3 labs/01-api/race.py
python3 labs/01-api/lost_response.py
```

With the reference solution, on the machine this was written on:

```text
20 requests with Idempotency-Key race-60cd4975 in 77 ms
  201 created                      1
  201 replayed                     6
  409 idempotency_key_in_use       13
call sessions that now exist for this key: 1
SAFE: one operation.
```

```text
2. retried with the same key: HTTP 201, replayed
call sessions that exist for this key: 1
SAFE: the retry did not repeat the work.
```

Your split between replays and 409s will differ. It depends on timing. The number of call sessions must be 1.

Explain, in your results file:

1. Why did 13 requests get 409 instead of a replay?
2. What would a good client do with that 409?
3. What happens if the process dies between phase 1 and phase 2?

**What this does not prove:**

- That 24 hours is long enough for your clients. Ask how long they retry.
- That it works across several servers on another database. SQLite has one writer at a time. On Postgres, read about `INSERT ... ON CONFLICT` and row locks.
- Anything about side effects outside this database. The carrier call is module 6.

- [ ] race.py and lost_response.py both say SAFE
- [ ] I wrote `results/01-api-design.md` with the outputs and the three answers

## Stage 5. Save it to Git (10 min)

```bash
./lab check 01
git status
git add -A
git status
git commit -m "Module 1: idempotent call creation"
git push -u origin module-01-api-design
gh pr create --fill --base main
```

The second `git status` should list your work (platform/idempotency.py, results/01-api-design.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: version the API by date (1 h)

Less help this time. The tests are in `tests/module01/test_versions_challenge.py`.

**The change:** customers asked for milliseconds. In version `2026-09-01`, `duration_seconds` becomes `duration_ms`. Clients that send no version, or `CallHub-Version: 2026-01-01`, must see exactly what they see today.

Requirements:

- `CallHub-Version` header picks the version. No header means `2026-01-01`.
- An unknown version returns `400 api_version_invalid`.
- The new shape applies to create, retrieve, list and transition responses.
- The same Idempotency-Key with a different version is a different request (`400 idempotency_key_reused`).

Work in `apps/callhub/callhub/calls/versions.py`. One design hint: write each breaking change as a small function that turns the old shape into the new one, and apply the functions in date order.

Then answer in your write-up: webhook payloads also contain call sessions. Which version should they use, and how would a customer upgrade?

- [ ] `./lab check 01` passes completely

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 01
git add -A
git status
git commit -m "Module 1 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
