# Module 1 review (30 min)

## Cheat sheet

- A network can lose any response. Design so that a retry is harmless.
- Client: one key per logical operation, reused on every retry. A UUID is fine.
- Server: claim the key, then do the work and save the response in one transaction.
- Same key and body: replay. Different body: 400. Still running: 409 + Retry-After.
- Scope keys by tenant. Expire them (CallHub: 24 hours). Store them durably.
- The tenant comes from the API key, never from the body. Reject unknown fields by name.
- Error shape: `type` and `code` for programs, `message` for people, `request_id` for support.
- Cursor pagination (`starting_after`) is stable while rows are added. OFFSET is not.
- Version by date. Each breaking change is a function from the old shape to the new one.

## Flashcards

<details><summary>What does "idempotent" mean?</summary>

Doing it twice has the same effect as doing it once.

</details>

<details><summary>Why is "save the key after the work" unsafe?</summary>

A crash between the two leaves the work done and no key. The retry does the work again.

</details>

<details><summary>Why can CallHub take over an "in progress" key after 30 seconds?</summary>

The work and the saved response commit in one transaction. If that never committed, the work never happened, so redoing it cannot duplicate anything.

</details>

<details><summary>Same key, different body. What should happen, and why?</summary>

400 `idempotency_key_reused`. It is a client bug. Replaying the old answer would hide it; running the new request would break the key's promise.

</details>

<details><summary>Why are keys scoped per tenant?</summary>

Two customers can pick the same key string. Without scoping, one would receive the other's saved response.

</details>

<details><summary>What does a 409 idempotency_key_in_use ask the client to do?</summary>

Wait (Retry-After: 1) and retry with the same key. It will then get the replay.

</details>

<details><summary>Why include the API version in the fingerprint?</summary>

The same body under two versions asks for two different response shapes. Treating them as one request would replay the wrong shape.

</details>

<details><summary>Why not use page numbers for lists?</summary>

New rows shift every page, so OFFSET skips or repeats items, and deep pages get slow. A cursor continues after an exact item.

</details>

## Interview questions

**1. A client times out creating a payment. What should it do?**
Retry with the same idempotency key, with backoff. The server either replays the first result or runs the request once. Without a key, the safe options are to look the payment up first or to accept the risk of paying twice.

**2. How would you implement idempotency keys?**
Store `(tenant, key, request fingerprint, status, response)`. Claim the key in a short transaction. Then do the work and save the response in one transaction, so a crash leaves nothing half-done. Replay completed keys, reject mismatched fingerprints, return 409 while in flight, and expire keys after a retention period.

**3. Where does this approach stop working?**
When the work calls another system that cannot join your transaction, such as a carrier or payment network. Then you pass a key to that system too, and you need a way to recover from "I sent it but do not know if it worked".

**4. How do you change an API without breaking customers?**
Additive changes ship to everyone. Breaking changes ship behind a version, and old versions keep their exact shape. Stripe pins each account to a date and transforms responses through small per-change functions.

**5. Why reject unknown parameters?**
A typo such as `destinaton` would otherwise be ignored silently, and the call would go to the wrong place or fail later. A loud, named error is cheaper.

## Explain it without notes

Close this page. In five minutes, out loud or on paper, explain to a non-engineer why a "Place call" button needs an idempotency key, using the lost-response story. Then explain what happens if the server crashes halfway through.

## Write a decision record

Create `docs/architecture/adr-0101-idempotency.md` from `docs/architecture/ADR-TEMPLATE.md`. Decide and justify:

- how long keys live, and why that number
- whether an in-flight duplicate should wait for the first request or get a 409
- what CallHub stores: the full response body, or only the resource id

## Portfolio write-up

Copy into `results/01-api-design.md` and fill in:

```markdown
## Safe retries for call creation

**Problem.** A lost response made clients choose between duplicate calls and no call.
**Approach.** (two phases, one transaction, what you scoped and expired)
**Evidence.** (race.py and lost_response.py before and after; ./lab check 01 output)
**Tradeoffs.** (extra write per request; 409 instead of waiting; storage)
**Next improvement.** (for example: wait-and-replay for in-flight duplicates)
```
