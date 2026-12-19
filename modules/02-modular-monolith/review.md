# Module 2 review (25 min)

## Cheat sheet

- Monolith: one deploy. Modular monolith: one deploy plus enforced module boundaries.
- Each module has one public file. Everything else is private.
- Dependencies point one way. Cycles mean the boundary is in the wrong place.
- Write the rules down as data (`architecture.json`) and check them in a test.
- Break a cycle with a domain event: the publisher announces, the subscriber reacts.
- CallHub's in-process events run inside the publisher's transaction: consistent, but coupled at runtime.
- Split into a service only for a measured reason: scale, runtime, failure domain, or team autonomy.

## Flashcards

<details><summary>What makes a monolith "modular"?</summary>

Enforced rules about which modules may use which, and only through public interfaces.

</details>

<details><summary>Why is a cycle between two modules a problem?</summary>

Neither can change, be tested, or be extracted without the other. They are one module pretending to be two.

</details>

<details><summary>How does an event break the calls/billing cycle?</summary>

Calls publishes "call completed" without knowing who listens. Billing subscribes. The import arrow now points from billing to the shared event bus, not to calls.

</details>

<details><summary>Why does CallHub run listeners inside the publisher's transaction?</summary>

So the usage record and the completed call commit together. No call is billed twice or not at all.

</details>

<details><summary>What is the cost of in-transaction listeners?</summary>

The request waits for every listener, and a failing listener fails the request.

</details>

<details><summary>Why did the stub checker print "0 violations"?</summary>

It checked nothing. A passing gate proves nothing until you have seen it fail.

</details>

<details><summary>Name two good reasons to extract a service.</summary>

Very different scaling needs; a different failure domain or runtime; a team that must deploy independently.

</details>

## Interview questions

**1. Monolith or microservices for a new product?**
A modular monolith first. One deploy and one database keep the team fast. Clear module boundaries keep the code changeable, and make extracting a service cheap once there is a measured reason.

**2. How do you stop modules from becoming tangled?**
Give each module one public interface, write the allowed dependencies down, and check them in CI with a test that parses imports. Review new edges in the rules file like any other design change.

**3. How do you remove a circular dependency?**
Find which side owns the fact. Let it publish an event; let the other side subscribe. Or move the shared concept into a lower module both may depend on.

**4. What changes when a module becomes a service?**
Function calls become network calls that can time out, fail halfway, or arrive twice. You need versioned contracts, retries with idempotency, and an event delivery story. Debugging crosses processes.

## Explain it without notes

Draw CallHub's modules and arrows from memory. Mark the two arrows the starter had wrong, and draw how events replaced them.

## Write a decision record

`docs/architecture/adr-0201-module-boundaries.md`: record the module list, the allowed directions, why `platform` depends on nothing, and when you would extract a service.

## Portfolio write-up

```markdown
## Enforced module boundaries in a modular monolith

**Problem.** calls and billing imported each other, so neither could change alone.
**Approach.** (rules as data, an AST-based checker, events to break the cycle)
**Evidence.** (checker output before and after; usage tests; the planted violation it caught)
**Tradeoffs.** (in-transaction listeners couple runtime; a checker only enforces what you wrote)
**Next improvement.** (for example: limit what each public.py may export)
```
