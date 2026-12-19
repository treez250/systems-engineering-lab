# Module 9 review (25 min)

## Cheat sheet

- Every system has a ceiling. Measure it with open-loop load that steps up.
- Past the ceiling, an unbounded queue turns overload into unlimited delay.
- Bound every queue. When full, reject fast with 429 and a Retry-After.
- Little's Law: items waiting = arrival rate x wait. Choose the bound from the wait you promise.
- Find the first bottleneck, fix or raise it, then find the next one.
- Clients must back off on 429, or rejection becomes extra load.
- Fair queuing stops one tenant's burst from delaying everyone else.
- Keep headroom below the measured ceiling for peaks.

## Flashcards

<details><summary>What does backpressure mean?</summary>

Telling senders to slow down when you are full, instead of accepting work you cannot finish in time.

</details>

<details><summary>State Little's Law.</summary>

Items in the system = arrival rate x time each spends there.

</details>

<details><summary>Throughput 1,340 a second, promised wait 0.5 s. Queue bound?</summary>

About 670 items.

</details>

<details><summary>Why is an unbounded queue dangerous?</summary>

Under overload it grows without limit: memory grows and every item waits longer, often longer than it is still useful.

</details>

<details><summary>Why use open-loop load to find a ceiling?</summary>

Closed-loop clients slow down when the server does, so they never push past the ceiling and hide the overload.

</details>

<details><summary>Why did 8 workers peak at 1,340, not 1,600?</summary>

Each 5 ms sleep really takes about 6 ms, because the operating system wakes threads late.

</details>

<details><summary>What does fair queuing protect?</summary>

Small tenants from large ones: each tenant gets turns, so a flood fills only its own lane.

</details>

## Interview questions

**1. How would you find the capacity of a service?**
Step up open-loop load and watch throughput, latency percentiles, queue depth and resource use. The ceiling is where throughput stops rising and latency starts climbing. Note what ran out first, on documented hardware.

**2. What do you do when traffic exceeds capacity?**
Short term: shed load early and clearly (429 with Retry-After), protect the most important work, keep queues bounded. Then scale the bottleneck, or reduce the work per request.

**3. Bounded or unbounded queues?**
Bounded, with a size derived from the latency you promise. An unbounded queue only hides overload until memory or patience runs out.

**4. How does a small team run a large system?**
Few moving parts, measured limits, headroom, and tools that make failure visible. Effort goes into the one bottleneck that matters now, not into general complexity.

## Explain it without notes

Draw the capacity table from stage 1 as a graph: publishes per second on the x axis, deliveries per second and p99 on the y axis. Mark the ceiling and say why latency explodes after it.

## Write a decision record

`docs/architecture/adr-0901-fanout-admission.md`: the queue bound and how you derived it, the 429 policy, what clients must do, and when you would add workers or machines.

## Portfolio write-up

```markdown
## Capacity and backpressure for a fan-out service

**Problem.** Past its ceiling the service accepted everything and delivered it seconds late.
**Approach.** (open-loop load steps; bounded queue; 429 with Retry-After; Little's Law for the bound)
**Evidence.** (capacity tables before and after; p99 held near 520 ms at 2x load)
**Tradeoffs.** (rejected work; clients must back off)
**Next improvement.** (for example: fair queuing per tenant; priorities)
```
