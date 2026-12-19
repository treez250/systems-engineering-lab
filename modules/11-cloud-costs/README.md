# Module 11. Cloud, rented or owned: a cost model that tells you when it flips

Inspired by 37signals' public writing on leaving the cloud.
Time: about 4 hours in all (study guide 35 min, lab 2 h 40 min, challenge 30 min, review 20 min). You build: a cost model with every assumption written down, sweeps that show what moves the answer, and a decision memo. Challenge: find the break-even point.

![Monthly cost for the example assumptions](diagram.svg)

## The problem, as a story

Someone reads that a company saved millions by leaving the cloud. Someone else reads that a startup died running its own servers. Both stories are true. Neither tells you what to do with CallHub.

The useful question is not "is the cloud expensive?" It is: **under which assumptions does each option win, and how close are we to the line?**

## What 37signals reported

David Heinemeier Hansson wrote in 2022 that 37signals would move its apps off the cloud. His argument, in short: renting computers is a poor deal for a medium-sized company with stable, predictable growth. In later posts he reported buying about $600,000 of servers, paying that back from savings, and projecting savings of more than $10 million over five years. Moving data out also cost money: The New Stack reported that egress from Google Cloud ran to hundreds of thousands of dollars.

Read those numbers as one company's case, with its own load shape, team and skills. The lesson that transfers is the method: write down every cost, including people, and see which ones dominate.

## The cost components

| Cost | Cloud | Rented dedicated | Owned |
|---|---|---|---|
| Compute | Pay for use; autoscaling pays for the average | Pay for servers sized for the peak | Buy servers, spread the price over years |
| Redundancy | Several zones for a premium | Rent a second site | Buy and run a second site |
| Spares | The provider's problem | The provider's problem | Yours |
| Database | Managed service | You run it | You run it |
| Bandwidth | Egress per TB, often the surprise | Usually a quota included | Transit contracts |
| People | Fewer operations hours | More | Most: hardware, networks, data centers |
| Migration | | One-time cost, spread out | One-time cost, spread out |

## What moves the answer

- **Scale.** Fixed costs (people, migration) dominate when small. Per-unit costs dominate when big.
- **Load shape.** Spiky load favors paying for the average (cloud). Flat, predictable load favors owning the peak.
- **People.** A team that already runs hardware well changes everything. Hiring that team is often the biggest line.
- **Availability.** Needing two sites roughly doubles owned and rented hardware.
- **Egress.** Data-heavy products pay for every byte leaving the cloud.

## When to use it, and what it costs

- Do this before any big infrastructure commitment, and again when scale or load shape changes a lot.
- Costs: getting real quotes, and admitting what your team can and cannot operate.
- Failure modes: leaving out people; comparing list prices with discounted ones; forgetting migration and egress; treating one assumption as a fact.

## On a voice platform

Real-time media is sensitive to latency and jitter, and some customers need their data in a specific country. Those requirements can decide the question before cost does. A useful model shows cost under each placement, so the business can see what a requirement really costs.

## Read

- [Why we're leaving the cloud](https://world.hey.com/dhh/why-we-re-leaving-the-cloud-654b47e0), David Heinemeier Hansson
- [The Big Cloud Exit FAQ](https://world.hey.com/dhh/the-big-cloud-exit-faq-20274010), David Heinemeier Hansson
- [Our cloud exit savings will now top ten million over five years](https://world.hey.com/dhh/our-cloud-exit-savings-will-now-top-ten-million-over-five-years-c7d9b5bd), David Heinemeier Hansson

## Files you will touch

- `labs/11-cost/model.py`: five cost functions, then the challenge
- `labs/11-cost/assumptions.example.json`: copy it, then replace every number with one you can source
- `results/11-cloud-costs-memo.md`: your decision memo

Next: [the lab](lab.md).
