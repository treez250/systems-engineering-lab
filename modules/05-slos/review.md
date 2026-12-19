# Module 5 review (25 min)

## Cheat sheet

- SLI = good / valid. SLO = target over a window. Budget = (1 - SLO) x total.
- Burn rate = bad share / (1 - SLO). 1x spends exactly the budget over the window.
- Measure what customers experience. Count 5xx as bad, 4xx as the client's mistake.
- Latency SLIs: share of requests under a threshold.
- Page only on multiwindow burn: long window (it matters) AND short window (still happening).
- 14.4x over 1 h and 5 min: page. 6x over 6 h and 30 min: page. 1x over 3 days and 6 h: ticket.
- A spent budget is a decision: slow feature work, fix reliability.
- API success can stay green while the product is down. Pick outcome SLIs too.

## Flashcards

<details><summary>10,000 requests, SLO 99.5%. How many bad requests are allowed?</summary>

50.

</details>

<details><summary>1% of requests fail, SLO 99.5%. What is the burn rate?</summary>

2x. 0.01 / 0.005.

</details>

<details><summary>Why does a burn-rate alert need two windows?</summary>

The long window shows enough budget is being spent to matter. The short one shows it is still happening, so it stops paging soon after recovery.

</details>

<details><summary>Why is a 400 usually not counted against availability?</summary>

It is the client's mistake. CallHub answered correctly.

</details>

<details><summary>Why not set the SLO to 100%?</summary>

Nothing is 100%. It leaves no budget for deploys or experiments, and any failure is a crisis.

</details>

<details><summary>What is the difference between an SLO and an SLA?</summary>

An SLO is an internal target. An SLA is a contract with penalties. Keep the SLO stricter.

</details>

<details><summary>Name an SLI the API logs cannot see.</summary>

Calls ringing on time; webhooks arriving; failures before the request reaches CallHub.

</details>

## Interview questions

**1. How would you define reliability for a calling API?**
Pick the user journeys that matter: placing a call, receiving events. For each, define an SLI as good events over valid events, measured as close to the customer as possible, and set an SLO with the business. Then alert on budget burn, not on single errors.

**2. Explain error budgets to a product manager.**
We agree in advance how much failure is acceptable, for example 0.5% of requests a month. While we are inside it, we ship freely. If we spend it, we pause risky launches and fix reliability. It replaces arguments with a shared number.

**3. Why are alerts on every error bad?**
They fire constantly for problems nobody can act on, so people mute them, and then they miss the real outage. Alert on symptoms that threaten the SLO.

**4. What does a 14.4x burn rate mean?**
The error rate is 14.4 times what the SLO allows. At that rate, one hour spends 2% of a 30-day budget, and the whole budget is gone in about two days.

## Explain it without notes

Explain to a new on-call engineer, in two minutes, why the fast-burn alert did not fire for a 40-second spike, and why that is good.

## Write a decision record

`docs/architecture/adr-0501-slos.md`: which SLIs you chose and why, what you left out, and how the alert thresholds were picked.

## Portfolio write-up

```markdown
## SLOs and burn-rate alerting for a calling API

**Problem.** Alerts were either constant noise or silent during real outages.
**Approach.** (SLIs from the access log; error budgets; multiwindow burn-rate rules; a report)
**Evidence.** (healthy run vs 10% fault run; which alerts fired and which did not)
**Tradeoffs.** (log volume; API-side SLIs miss failures before the server)
**Next improvement.** (for example: an outcome SLI for "call rang within 10 s")
```
