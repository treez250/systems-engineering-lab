# Module 11 review (20 min)

## Cheat sheet

- Ask "under which assumptions does each option win?", not "which is cheaper?".
- Count everything: compute, database, storage, egress, redundancy, spares, people, migration.
- People usually dominate at small scale.
- Spiky load favors paying for the average; flat load favors owning the peak.
- Two sites roughly double rented and owned hardware.
- Sweep one assumption at a time to see what flips the answer.
- Whole servers make break-even a band, not a point.
- A memo states the recommendation, its conditions, and when to revisit.

## Flashcards

<details><summary>Why does the cloud win at small scale in the example?</summary>

People cost more than machines there, and the cloud needs the fewest operations hours.

</details>

<details><summary>How does load shape change the answer?</summary>

Autoscaling pays for average load. Owned or rented servers are sized for the peak. The spikier the load, the more the cloud saves.

</details>

<details><summary>Why is egress often the surprise?</summary>

Data leaving a cloud is billed per byte, and it grows with users and with any move to another provider.

</details>

<details><summary>Why is break-even a band?</summary>

Servers come in whole units, so cost jumps in steps as traffic grows. Near the crossover the order can flip back and forth.

</details>

<details><summary>Name three things a cost model leaves out.</summary>

Latency, data residency, lock-in, the risk of a failed migration, and the team's time to learn new skills.

</details>

<details><summary>What does a good decision memo end with?</summary>

The triggers for revisiting it: a traffic level, a price change, a team change.

</details>

## Interview questions

**1. Should we leave the cloud?**
It depends on scale, load shape, the team's skills and the availability we need. I would model total cost for each option with sourced assumptions, including people and migration, sweep the uncertain inputs, and state the conditions under which each option wins. Cost is one input; latency, residency and risk are others.

**2. What do teams usually forget in cloud cost comparisons?**
People, egress, redundancy, spares, migration costs, and discounts on both sides. And that hardware needs replacing.

**3. How do you present a decision under uncertainty?**
A recommendation with its conditions, the assumptions with sources, a sensitivity table showing what flips it, what the model leaves out, and a date or trigger to revisit.

## Explain it without notes

Explain to a founder, in two minutes and without numbers, why the same company might be right to rent cloud servers today and to own servers in three years.

## Write a decision record

`docs/architecture/adr-1101-hosting.md`: the hosting choice, the assumptions behind it, and the triggers that would reopen it.

## Portfolio write-up

```markdown
## A hosting cost model that shows when the answer flips

**Problem.** "Cloud versus owned" was argued from anecdotes.
**Approach.** (a transparent model with every assumption sourced; sweeps; a break-even search)
**Evidence.** (totals and sweep tables; break-even near 20,000 peak requests a second with the example inputs)
**Tradeoffs.** (illustrative inputs; people modeled as fractions)
**Next improvement.** (for example: real quotes, stepped hiring costs, a five-year cash view)
```
