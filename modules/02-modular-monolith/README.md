# Module 2. A modular monolith with boundaries you can enforce

Inspired by Shopify's public writing on deconstructing its monolith.
Time: about 4 hours in all (study guide 40 min, lab 2 h 5 min, challenge 1 h, review 25 min). You build: a boundary checker, and the fix for the violations it finds. Challenge: a new module that only listens to events.

![Module boundaries](diagram.svg)

## The problem, as a story

CallHub is one program. That is good: one deploy, one database, one place to debug.

But inside, the modules started reaching into each other:

- `calls` imports `billing` to record usage when a call ends.
- `billing` imports `calls.store` to count completed calls.

Now they import each other. Change how calls are stored, and billing breaks. Nobody decided this. It grew one convenient import at a time.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Monolith | One deployable program |
| Modular monolith | One deployable program, split into modules with enforced rules about who may use whom |
| Module boundary | The line between a module's public interface and its private insides |
| Public interface | The only file others may import. In CallHub: `<module>/public.py` |
| Dependency direction | Which way imports may point. `calls -> notifications` is allowed; the reverse is not |
| Cycle | Two modules that depend on each other, directly or through others |
| Domain event | A fact one module announces, such as `call_session.completed`, without knowing who listens |

## The rules CallHub uses

They live in `apps/callhub/architecture.json`:

1. A file belongs to the module named by its first folder under `callhub/`.
2. A module may import another only if it is listed in `may_import`.
3. Even then, only through `callhub.<module>.public`. Never `store.py` or `service.py`.
4. `platform` is shared plumbing. Everyone may use it. It may use no one.
5. `app.py` wires everything together, so it is exempt.

Rules on paper drift. Rules in a test do not. You write the test.

## Breaking a cycle with events

Billing needs to know when a call completes. Calls should not know billing exists.

So calls *announces* the fact, and billing *subscribes*:

```python
# calls/service.py
app.events.publish(conn, "call_session.completed", {"tenant_id": ..., "call_session_id": ..., "duration_seconds": ...})

# billing/public.py
app.events.subscribe("call_session.completed", on_call_completed)
```

CallHub's event bus (`platform/events.py`) runs listeners *inside the publisher's transaction*. So the usage record and the completed call commit together, or not at all. That keeps the data correct without a queue.

The trade: listeners slow the publisher down, and a failing listener fails the whole request. If that ever hurts, you move the listener to the outbox (the `events` table) and process it later.

## When to split a module into its own service

Not because "microservices are modern". Split when one of these is true and measured:

- It needs to scale very differently (for example, media processing vs. the API).
- It needs a different runtime, language or failure domain.
- A separate team deploys it on a separate schedule, and the shared deploy really blocks them.

Shopify chose a modular monolith over microservices because a distributed system adds network failures, versioned contracts between services, and harder debugging. Good module boundaries give you most of the benefit first, and make a later split cheap.

## When to use it, and what it costs

- Use it as soon as more than a few people work in one codebase, or as soon as you catch a cycle.
- Costs: an interface file per module, events where a direct call was simpler, and a checker to maintain.
- Failure modes: a `public.py` that re-exports everything (the rule holds, the boundary does not); a `platform` module that grows into a junk drawer.

## On a voice platform

Call control, billing, analytics, translation and notifications all care about the same call. If billing reads call tables directly, every change to call storage needs a billing change. Events let each part keep its own data.

## Read

- [Deconstructing the Monolith: Designing Software that Maximizes Developer Productivity](https://shopify.engineering/deconstructing-monolith-designing-software-maximizes-developer-productivity), Shopify Engineering
- [The follow-up post on the state of Shopify's monolith](https://shopify.engineering/shopify-monolith), Shopify Engineering

## Files you will touch

- `tools/archcheck.py`: `find_violations()`
- `apps/callhub/callhub/calls/service.py`, `billing/public.py`, `billing/usage.py`: the fix
- Challenge: a new `analytics` module, `app.py`, `architecture.json`, a migration

Next: [the lab](lab.md).
