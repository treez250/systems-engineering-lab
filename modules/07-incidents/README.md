# Module 7. Incidents: diagnose with evidence, write it up without blame

Inspired by Cloudflare's public postmortems, especially the July 2, 2019 outage caused by one regular expression.
Time: about 5 hours in all (study guide 45 min, lab 3 h, challenge 1 h, review 30 min). You build: a live incident, its postmortem, and config validation that prevents a repeat. Challenge: reconstruct a past incident from its logs.

![A config change is a deploy](diagram.svg)

## The problem, as a story

Someone adds a routing rule so calls to a partner's SIP domain land in the partners queue. The rule looks harmless:

```text
^sip:([a-z0-9]+\.?)+@partner\.example$
```

It deploys in seconds, because it is "just config". Within ten seconds, CallHub drops from about 350 requests per 5 seconds to under 50, and p99 latency climbs from 25 ms to over 3 seconds.

Every new call runs every routing rule. This rule takes over a second on an ordinary SIP address such as `sip:afterhoursnurselinepager7@pbx.example`. In the standard Python build, while one thread runs a regular expression, every other thread in the process waits.

Cloudflare's 2019 outage had the same core: a regular expression in a rule pushed everywhere at once, CPU pinned at 100%, and a protection against runaway expressions that was missing. Their postmortem says it was more than one bad regex: the deploy path and the missing guard mattered as much.

## Why that regex is slow

`([a-z0-9]+\.?)+` means "one or more groups, each made of letters, optionally ending in a dot". A string of 20 letters with no dots can be split into groups in about a million different ways. When the match fails at the end (the domain is not `partner.example`), the engine tries all of them. Each extra character doubles the work. This is called catastrophic backtracking.

The fix for this rule is simple: `^sip:[a-z0-9.]+@partner\.example$` matches the same addresses with no nesting. The fix for the *system* is harder: never let an unchecked rule reach production.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Incident | Something unplanned that hurts customers and needs a response now |
| Mitigation | Stop the bleeding (roll back, turn off a feature). Not yet the fix |
| Root cause / contributing factors | Why it happened. Usually several things lined up, not one |
| Blameless postmortem | A write-up that asks how the system allowed the mistake, not who made it |
| Timeline | What happened when, each line backed by evidence |
| Corrective action | A change that makes a repeat less likely or less harmful, with an owner |
| Last known good | The previous config, kept so a rollback is one command |

## How to work an incident

1. **Mitigate first.** If something changed just before the impact, roll it back. Diagnose after.
2. **Find what changed.** Deploys, config pushes, traffic, a dependency. Line the change log up against the graphs.
3. **Prove it, do not assume it.** Recent is not the same as guilty. In the challenge, rolling back the most recent deploy wastes six minutes.
4. **Write down the timeline as you go,** with the source of each line.

## A good postmortem

- Starts with the impact in numbers: who, how many, how long.
- Has a timeline where every line points at evidence.
- Separates what is **proven**, what is **likely**, and what is **unknown**.
- Lists contributing factors without blaming people.
- Ends with corrective actions, each with a type (prevent, detect, contain, respond) and an owner.

## When to use it, and what it costs

- Write one for every customer-visible incident, and for near misses that taught you something.
- Costs: a few hours, and honesty in public.
- Failure modes: a single "root cause" that hides the other factors; action items nobody owns; blame, which teaches people to hide mistakes.

## On a voice platform

Routing rules, dial plans, codec settings and number mappings are configuration that changes often and runs on every call. Treat each change as a deploy: validate it, roll it out gradually, keep the last known good one ready.

## Read

- [Details of the Cloudflare outage on July 2, 2019](https://blog.cloudflare.com/details-of-the-cloudflare-outage-on-july-2-2019/), Cloudflare blog
- [Postmortem Culture: Learning from Failure](https://sre.google/sre-book/postmortem-culture/), Site Reliability Engineering, chapter 15

## Files you will touch

- `apps/callhub/callhub/routing/validate.py`: `problems()`
- `apps/callhub/callhub/routing/rules.py`: only accept configs that pass
- `docs/incidents/`: your postmortem, from `TEMPLATE.md`
- Challenge: `labs/07-incident/past-incident/answers.json`

Next: [the lab](lab.md).
