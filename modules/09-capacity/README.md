# Module 9. Capacity and backpressure: know your ceiling, say no politely

Inspired by WhatsApp's public writing on serving millions of connections per server with a small team.
Time: about 4 hours in all (study guide 40 min, lab 2 h 5 min, challenge 40 min, review 25 min). You build: admission control with a bounded queue and honest 429s, and a measured capacity table. Challenge: fair queuing, so one noisy tenant cannot starve the rest.

![Backpressure](diagram.svg)

## The problem, as a story

A contact center publishes "call waiting" to 50 agents' screens. One message becomes 50 deliveries. On a normal day that is fine.

On a busy Monday, publishes arrive faster than the workers can deliver. Nothing fails. Nothing is rejected. The queue just grows: 1,000 items, then 13,000. Each new message waits behind all of them. By the time an agent sees "call waiting", the caller has hung up.

The system never said "I am full". It said "yes" to everything and then delivered it too late to matter.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Throughput | Work finished per second |
| Capacity, ceiling | The most throughput the system can sustain |
| Fan-out | One input becomes many outputs (1 publish, 50 deliveries) |
| Backpressure | Telling the sender to slow down when you are full |
| Admission control | Deciding at the door whether to accept work |
| Bounded queue | A queue with a maximum length |
| Load shedding | Rejecting some work on purpose, so the rest is served on time |
| Open loop / closed loop | Load that arrives on a timetable, versus load that waits for each answer before sending the next |
| Little's Law | Items in the system = arrival rate x time each spends there |

## Little's Law, as a design tool

If 1,340 deliveries per second leave the queue and you promise a wait under half a second, the queue may hold about 1,340 x 0.5 = 670 items. Anything beyond that cannot be delivered within your promise. Rejecting it immediately (429, with a Retry-After) is kinder than accepting it and delivering it late.

## Finding the first bottleneck

Every system has one resource that runs out first. In the lab's fan-out service, each delivery waits about 6 ms on a simulated network call. So 8 workers can do at most about 8 / 0.006, around 1,340 deliveries a second, whatever the CPU is doing. More workers raise the ceiling, until something else (the CPU, Python's interpreter lock, memory, the network) runs out instead.

Notice the 6 ms: the code asks to sleep 5 ms, and the operating system wakes it about 1 ms late. Module 3 measured exactly that overshoot.

## What WhatsApp's story teaches

WhatsApp reported pushing one server past 2 million TCP connections in early 2012, with a very small engineering team. The lessons that transfer:

- Measure the real limits of one box before adding boxes.
- Tune what you measured, not what you guessed.
- Keep headroom: later reports say they ran fewer connections per server than the maximum, because busy servers need room for peaks.
- Simplicity is a capacity feature. Fewer moving parts means fewer things to run out.

## When to use it, and what it costs

- Every queue between two parts of a system needs a bound and a policy for when it is full.
- Costs: some requests are rejected on purpose; clients must handle 429 and retry later; picking the bound needs a latency target.
- Failure modes: unbounded queues (memory grows, latency grows, nobody notices until it is too late); bounds so large they promise nothing; retries without backoff that turn a 429 into more load.

## On a voice platform

Agent notifications, call events to customers, recording uploads and transcription jobs are all fan-out or queue workloads. A late "call waiting" is worse than none. Fairness matters too: one customer's broadcast must not delay another customer's calls.

## Read

- [1 million is so 2011](https://blog.whatsapp.com/1-million-is-so-2011), WhatsApp blog
- [WhatsApp scaling](https://www.erlang-factory.com/upload/presentations/558/efsf2012-whatsapp-scaling.pdf), Rick Reed, Erlang Factory 2012 (slides)

## Files you will touch

- `labs/09-capacity/admission.py`: `BoundedQueue`, and the challenge `FairQueue`
- `results/09-capacity.json` and `results/09-capacity.md`

Next: [the lab](lab.md).
