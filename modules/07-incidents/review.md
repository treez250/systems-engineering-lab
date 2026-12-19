# Module 7 review (30 min)

## Cheat sheet

- Mitigate first (roll back the recent change), diagnose second.
- Find what changed; line it up against the graphs; prove it before you call it the cause.
- A config change is a deploy. Validate it, roll it out gradually, keep the last known good.
- Nested repetition such as `(x+)+` can backtrack catastrophically. Each character doubles the work.
- A runaway regex cannot be interrupted in-process in Python. Check patterns in a child process with a time limit.
- Defense in depth: validate in the deploy tool and when loading.
- Postmortems: impact in numbers, an evidenced timeline, proven vs likely vs unknown, contributing factors, owned actions.
- Blameless: ask how the system allowed it, not who did it.

## Flashcards

<details><summary>What is catastrophic backtracking?</summary>

A pattern with nested repetition tries every way of splitting the input when a match fails. The work doubles with each extra character.

</details>

<details><summary>Why roll back before you know the cause?</summary>

Customers are hurting now. If a recent change is a plausible cause and rollback is safe, it is the fastest way to end the impact. Diagnosis can continue afterwards.

</details>

<details><summary>Why did /healthz get slow too, when it runs no regex?</summary>

In the standard Python build, while one thread runs a regular expression, the global interpreter lock stops every other thread in the process.

</details>

<details><summary>Why validate in reload() as well as in the deploy tool?</summary>

Anything can write the file directly and skip the deploy tool. The last line of defense is where the config is loaded.

</details>

<details><summary>What three kinds of statement should a postmortem separate?</summary>

Proven by evidence, likely but unproven, and unknown.

</details>

<details><summary>What made the 13:55 deploy look guilty in the challenge?</summary>

It was the most recent change. The evidence (the dialer kept looping for 7 minutes after it; rolling it back changed nothing) said otherwise.

</details>

<details><summary>Name the four types of corrective action.</summary>

Prevent, detect, contain (limit the damage), respond (fix faster).

</details>

## Interview questions

**1. Walk me through how you handle an incident.**
Confirm impact and declare it. Mitigate fast, usually by rolling back the most recent relevant change. Communicate status on a schedule. Once stable, find the cause with evidence. Afterwards, write a blameless postmortem with a timeline and owned corrective actions.

**2. What makes a postmortem useful?**
Concrete impact, an evidenced timeline, honest separation of what is known and unknown, contributing factors rather than one root cause, and a small number of actions with owners and dates. And people actually read it.

**3. Why do config changes cause so many outages?**
They often skip the testing and gradual rollout that code gets, they apply everywhere at once, and they look harmless. Treat them as deploys.

**4. How would you protect a service from user-supplied regular expressions?**
Use an engine without backtracking (RE2-style), or limit pattern features, or run matching with a time budget in a separate process, and validate patterns against hostile inputs before accepting them.

## Explain it without notes

Explain to a non-engineer why one line in a config file stopped calls for everyone, and why "be more careful" is not a corrective action.

## Write a decision record

`docs/architecture/adr-0701-routing-config.md`: how routing config is validated, where, what the time budget is, and how a bad config is rejected at load time.

## Portfolio write-up

```markdown
## A one-line config outage, end to end

**Problem.** A routing rule with catastrophic backtracking took p99 from 25 ms to 4 s.
**Approach.** (live incident, rollback, offline proof, blameless postmortem, validation in a child process with a time limit, last-known-good on reload)
**Evidence.** (the timeline, the regex timing, the refused deploy)
**Tradeoffs.** (validation adds a process start to each deploy; heuristics miss some slow patterns)
**Next improvement.** (for example: staged rollout of config to one tenant first)
```
