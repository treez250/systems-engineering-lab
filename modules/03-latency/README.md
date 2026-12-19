# Module 3. Latency: measure before you guess

Inspired by Jeff Dean's "latency numbers every programmer should know" and his paper with Luiz Barroso, "The Tail at Scale".
Time: about 4 hours in all (study guide 40 min, lab 2 h 25 min, challenge 45 min, review 25 min). You build: percentile math, a measurement of CallHub, and one change the numbers justify. Challenge: tail latency under fan-out, and hedged requests.

![Where the time goes](diagram.svg)

## The problem, as a story

CallHub's health check takes about 650 microseconds. Reading one row from SQLite takes about 2.

So where do the other 648 go? Most engineers would guess "the database" or "Python is slow". Both guesses are wrong here, and you will prove it.

## Orders of magnitude

You do not need exact numbers. You need to know which things are a thousand times slower than which.

| Operation | Rough time | Source |
|---|---|---|
| A Python function call | tens of nanoseconds | measured in this lab |
| Main memory reference | about 100 ns | the latency-numbers gist |
| sha256 of 1 KB | under 1 microsecond | measured in this lab |
| SQLite read by primary key, warm | a few microseconds | measured in this lab |
| SQLite commit that waits for the disk | about 100 microseconds | measured in this lab |
| Round trip inside one datacenter | about 500 microseconds | the latency-numbers gist |
| California to the Netherlands and back | about 150 ms | the latency-numbers gist |

The gist's numbers are from around 2012. Hardware has changed; the gaps between rows mostly have not. Your own measurements beat any table.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Latency | How long one request takes |
| Throughput | How many requests finish per second |
| p50, p95, p99 | The time that 50%, 95%, 99% of requests beat. p99 = 30 ms means 1 in 100 took longer |
| Tail | The slow end: p99, p99.9, max |
| Nearest-rank percentile | Sort the samples, take the one at position ceil(p/100 x n). Always a real sample |
| Fan-out | One request that waits for many backends |
| Hedged request | Send a second copy if the first is slow, use whichever answers first |

## Why averages lie

Two requests in a hundred take a full second. The other 98 take 10 ms. The average is about 30 ms. It looks healthy. But one user in fifty waited a second.

Percentiles show that. The p99 of that data is 1000 ms.

## Why the tail matters more at scale

If one backend is slow 1% of the time, a request that needs 100 backends is slow whenever *any* of them is. The chance of that is 1 - 0.99^100, which is about 63%.

<!-- widget:fanout -->

So in large systems, rare slowness becomes the normal case. "The Tail at Scale" describes ways to live with it, including hedged requests: if a backend has not answered by its p95, send a second copy elsewhere. You simulate that in the challenge.

## Measuring well

- Time many runs and report percentiles, not one run.
- Batch very fast operations. The stopwatch itself costs tens of nanoseconds.
- Separate the first run (cold caches) from later runs.
- Write down the machine, the versions and the command. A number without them cannot be compared.
- Change one thing, measure again. Otherwise you do not know what helped.

## On a voice platform

For ordinary phone calls, ITU-T recommendation G.114 suggests keeping one-way delay under about 150 ms. Translation cannot meet that, so every stage counts. In live translation, the delay is the sum of stages: waiting for the speaker to stop, speech to text, translation, text to speech, and the network both ways. The lab's simulator uses illustrative numbers to show which stage to attack first. The lesson transfers to real measurements: fix the biggest wait, not the most interesting one.

## Read

- [Latency numbers every programmer should know](https://gist.github.com/jboner/2841832), the community gist crediting Jeff Dean and Peter Norvig
- [The Tail at Scale](https://research.google/pubs/pub40801/), Jeffrey Dean and Luiz Andre Barroso, Communications of the ACM, 2013

## Files you will touch

- `labs/03-latency/stats.py`: percentile, summary and histogram
- `apps/callhub/callhub/platform/db.py`: the change the numbers point to
- Challenge: `labs/03-latency/tail.py`

Next: [the lab](lab.md).
