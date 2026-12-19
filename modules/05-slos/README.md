# Module 5. SLOs, error budgets, and alerts worth waking up for

Inspired by Google's Site Reliability Engineering books.
Time: about 4 hours in all (study guide 40 min, lab 2 h 20 min, challenge 45 min, review 25 min). You build: an SLO calculator, multiwindow burn-rate alerts and a reliability report. Challenge: an SLO for webhook delivery.

![From requests to a page](diagram.svg)

## The problem, as a story

CallHub has two alerts. One fires whenever a single request fails, so it fires all day and everyone has muted it. The other checks that the process is running, so it never fires, even when every request returns 500.

The team cannot answer the only question that matters: are customers getting what they need right now, and is it getting worse?

## Vocabulary, with numbers

| Term | Plain meaning | Example |
|---|---|---|
| SLI | A measured share of good events | 9,990 good of 10,000 = 99.9% |
| SLO | The target for an SLI over a window | 99.5% of API requests succeed over 30 days |
| Error budget | The bad events you are allowed | 10,000 requests at 99.5% = 50 bad |
| Budget consumed | Bad events so far / allowed bad | 40 / 50 = 80% |
| Burn rate | How fast you spend the budget, relative to "exactly on budget" | 1% bad against a 0.5% budget = 2x |
| SLA | A contract with a penalty. Keep the SLO stricter than any SLA | Credits if under 99.0% |

At a burn rate of 2x, a 30-day budget lasts 15 days. At 14.4x, it lasts about 2 days, and one hour of it uses 2% of the month.

<!-- widget:error-budget -->

## Choosing what to measure

Measure what the customer experiences, as close to them as you can.

- **Availability:** of the API requests that count, how many did not fail because of us? In CallHub, a 5xx is bad and a 4xx is the client's mistake.
- **Latency:** how many finished within a threshold, such as 250 ms? A threshold is easier to reason about than a percentile, and it works with budgets.
- **The outcome:** in module 7's past incident, the API was 100% available while no calls rang for 28 minutes. Sometimes the right SLI is "calls ring within 10 seconds", not "API returns 201".

## Alerts that mean something

A page should mean: real users are affected, it is still happening, and a human can help.

The SRE Workbook's answer is a **multiwindow, multi-burn-rate** alert:

| Alert | Long window | Short window | Burn threshold | Action |
|---|---|---|---|---|
| Fast burn | 1 hour | 5 minutes | 14.4x | Page now |
| Slow burn | 6 hours | 30 minutes | 6x | Page |
| Steady burn | 3 days | 6 hours | 1x | Ticket |

Both windows must be over the threshold. The long window proves it matters. The short window proves it is still happening, so a page does not fire for a spike that already ended.

## Error budgets as a decision tool

If the budget is healthy, ship features and take risks. If it is spent, slow down and spend the time on reliability. The budget turns "are we reliable enough?" from an argument into a number both sides agreed to in advance.

## When to use it, and what it costs

- Use SLOs for anything customers depend on, starting with the two or three journeys that matter most.
- Costs: you must log every request, agree targets with the business, and act when the budget runs out.
- Failure modes: measuring what is easy rather than what matters; targets of 100%, which leave no room to change anything; too many SLOs, so none gets attention.

## On a voice platform

Good SLIs: calls connect within a few seconds of the request; webhooks arrive within a minute; translation starts within a target delay. API success alone can stay green during a real outage, as module 7 shows.

## Read

- [Service Level Objectives](https://sre.google/sre-book/service-level-objectives/), Site Reliability Engineering, chapter 4
- [Implementing SLOs](https://sre.google/workbook/implementing-slos/), The Site Reliability Workbook, chapter 2
- [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/), The Site Reliability Workbook, chapter 5

## Files you will touch

- `labs/05-slo/slo.py`: the calculator and the alert rules
- `docs/slo.md` and `docs/runbooks/high-error-rate.md`: your SLO and runbook
- Challenge: `delivery_sli()` in `slo.py`

Next: [the lab](lab.md).
