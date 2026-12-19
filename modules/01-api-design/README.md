# Module 1. API design that survives retries

Inspired by Stripe's public engineering writing on idempotency and API design.
Time: about 5 hours in all (study guide 50 min, lab 2 h 40 min, challenge 1 h, review 30 min). You build: idempotent call creation. Challenge: date-based API versions.

![Idempotency keys: one operation per key](diagram.svg)

## The problem, as a story

A customer's server asks CallHub to place a call.

1. CallHub creates the call and sends back `201 Created`.
2. A load balancer times out first. The customer never sees the 201.
3. The customer's code does not know whether the call exists.

Now it has two bad choices:

- **Retry**, and maybe ring the person twice.
- **Give up**, and maybe never ring them at all.

A network can always lose a response. So the fix cannot be "make the network reliable". The fix is to make a retry harmless.

## Vocabulary

| Term | Plain meaning | Example |
|---|---|---|
| Idempotent | Doing it twice has the same effect as doing it once | `PUT /lights {"on": true}` |
| Idempotency key | A unique string the client sends with a POST, and reuses on every retry of that one operation | `Idempotency-Key: 7f3c9a2e-...` |
| Fingerprint | A hash of what the client asked for: method, path, body, API version | `sha256("POST /v1/call-sessions ...")` |
| Replay | Returning the saved response instead of doing the work again | `Idempotent-Replayed: true` |
| At-least-once | Every message arrives, some more than once | Webhooks |
| Effectively once | At-least-once delivery plus de-duplication by key | Idempotent POST |

## How an idempotency key works

The client makes one key per *logical operation*, such as "call Jane about order 42". It sends the same key on every retry of that operation.

The server keeps a table: `(tenant, key) -> fingerprint, status, saved response`. Then:

| What arrives | What CallHub does |
|---|---|
| A new key | Run the operation. Save the status and body with the key. |
| The same key, same fingerprint, finished | Return the saved response. Add `Idempotent-Replayed: true`. |
| The same key, different fingerprint | `400 idempotency_key_reused`. The client has a bug. |
| The same key while the first is still running | `409 idempotency_key_in_use` with `Retry-After: 1`. |
| The same key after 24 hours | Treat it as new. The key has expired. |
| No key at all | Run the operation every time. |

## The hard part: crashes in the middle

Three ways to get this wrong. Each one fails a test in the lab.

**Save the key after the work.** The process dies between the two. The work exists, the key does not. The retry does the work again: a duplicate.

**Save the key before the work, and never clean up.** The work fails. The key stays "in progress" forever. Every retry gets 409 until the key expires: a stuck customer.

**Keep keys in memory.** A restart forgets them. The first retry after a deploy creates a duplicate.

The fix has two phases:

1. **Claim the key** in a short transaction.
2. **Do the work and save the response in one transaction.** Both commit, or neither does.

Because phase 2 is all or nothing, a crash can never leave half an operation. So a claim that is older than 30 seconds can be safely taken over. Its work never happened.

## Other API rules CallHub follows

**The tenant comes from the API key, never from the body.** If the body could say `"tenant_id": "other-company"`, any customer could act as any other. CallHub rejects unknown fields by name:

```json
{"error": {"type": "invalid_request_error", "code": "parameter_unknown",
           "param": "tenant_id", "message": "Unknown parameter: tenant_id. The tenant comes from your API key."}}
```

**One error shape everywhere.** Clients branch on `type` and `code`, which never change. `message` is for humans and may change. `request_id` lets support find the log line.

**Cursor pagination.** `GET /v1/call-sessions?limit=10&starting_after=cs_...` continues after an exact item. Page numbers (`OFFSET`) skip or repeat rows when new ones arrive, and get slower the deeper you go. Module 4 measures that.

**Versions by date.** A client pins `CallHub-Version: 2026-01-01`. A breaking change ships as a new date. Old clients never see it. You build this in the challenge.

**Webhooks are a separate contract.** CallHub writes every event to an `events` table in the same transaction as the change (an outbox). A worker delivers them later, at least once, signed with HMAC. Module 6 tests that under failure.

## When to use it, and what it costs

Use idempotency keys on every POST that creates something or moves something: calls, messages, payments, credits.

The costs are real:

- One extra write per request, and storage for 24 hours of keys.
- More code paths: replay, mismatch, in-flight, expiry, takeover.
- It only protects work inside the same database transaction. A call to an outside system (the carrier) needs its own key. Module 6 shows what happens without one.

Ways it still fails:

- Keys shared across tenants: one customer gets another's response.
- A fingerprint that ignores a field: two different requests look the same.
- A retention period shorter than your clients' retry window.

## On a voice platform

Placing an outbound call, starting a translation session, sending an SMS, charging credits. Each of these must not happen twice, and each runs over networks that drop responses. The same idea protects CallHub's own calls to the carrier.

## Read

- [Designing robust and predictable APIs with idempotency](https://stripe.com/blog/idempotency), Stripe engineering blog
- [Idempotent requests](https://docs.stripe.com/api/idempotent_requests), Stripe API reference
- [Implementing Stripe-like idempotency keys in Postgres](https://brandur.org/idempotency-keys), Brandur Leach
- [Receive Stripe events with webhooks](https://docs.stripe.com/webhooks), Stripe docs

## Files you will touch

- `apps/callhub/callhub/platform/idempotency.py`: `run()`, the whole guided lab
- `apps/callhub/callhub/calls/versions.py`: the challenge
- `docs/api/call-sessions.md`: the contract you are implementing

Next: [the lab](lab.md).
