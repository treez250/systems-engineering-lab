# Module 3 lab: find where the time goes, and fix the biggest part

**Time: about 4 hours in all.** Study guide 40 min, lab 2 h 25 min, challenge 45 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 1 h 3 min. Rebuild modules 0 to 2 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-03-latency
```

## Stage 1. Build the stopwatch math, then run the baseline (30 min)

The benchmark needs percentiles. Write them first.

Open `labs/03-latency/stats.py` and implement `percentile`, `summarize` and `histogram`. The rules and worked examples are in the docstrings. Check:

```bash
./lab check 03
```

The `PercentileTest` and `ToolsUseYourStatsTest` tests should pass. One trap is waiting for you: `99.9 / 100 * 1000` in floating point is `999.0000000000001`, so `ceil` gives 1000, not 999. The test for p99.9 catches it.

Now measure this machine:

```bash
python3 labs/03-latency/bench.py --quick --save
```

On the machine this was written on (Apple laptop, Python 3.14, quick mode):

```text
operation                                            p50         p95         p99         max
function call                                      15 ns       16 ns       37 ns       52 ns
dict lookup                                        25 ns       28 ns       33 ns       41 ns
json.dumps of a 1 KB event                        3.1 us      3.4 us      3.5 us      6.8 us
sha256 of 1 KB                                    766 ns      787 ns      1.1 us      1.6 us
SQLite read by primary key                        1.7 us      1.9 us      3.9 us     12.8 us
SQLite insert + commit, synchronous=NORMAL       18.7 us     24.2 us     30.0 us     46.0 us
SQLite insert + commit, synchronous=FULL         79.6 us     97.9 us    114.9 us    119.6 us
HTTP GET /healthz over loopback                 649.0 us    934.2 us     1.51 ms     2.62 ms
HTTP POST /v1/call-sessions                      1.75 ms     2.40 ms     3.16 ms     8.02 ms
time.sleep(0.001)                                1.26 ms     1.27 ms     1.30 ms     1.30 ms
```

Your numbers will differ. The gaps between rows matter more than the rows.

- [ ] `results/03-latency.json` exists, with your machine described in it

## Stage 2. Find the problem (20 min)

Look at three rows together:

- SQLite read by primary key: about 2 us
- HTTP GET /healthz: about 650 us
- `/healthz` runs one SQLite query

Something other than the query costs over 600 us. The benchmark also prints a hint: how many SQLite connections CallHub opened during the HTTP rows.

Test the obvious suspect. Run this in Python:

```python
import sqlite3, time, tempfile, os
path = tempfile.mktemp(suffix=".db")
sqlite3.connect(path).execute("PRAGMA journal_mode=WAL").close()
start = time.perf_counter()
for _ in range(2000):
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)
    conn.execute("PRAGMA foreign_keys = ON"); conn.execute("PRAGMA busy_timeout = 10000")
    conn.execute("SELECT 1").fetchone(); conn.close()
print((time.perf_counter() - start) / 2000 * 1e6, "us per open + query + close")
```

On the author's laptop: about 400 us. A query on an already-open connection: under 1 us. `Database.read()` and `Database.transaction()` open a new connection every time.

- [ ] I can say, with a number, what most of a `/healthz` request is spent on

## Stage 3. Implement one change (45 min)

Make `Database` keep idle connections and hand them out again.

In `apps/callhub/callhub/platform/db.py`:

1. Give `Database` a `queue.LifoQueue` of idle connections, with a small maximum (8 is plenty).
2. `_acquire()`: take an idle connection, or `connect()` a new one if none is idle.
3. `_release(conn)`: if `conn.in_transaction`, roll it back first. Put it back, or close it if the queue is full.
4. Use them in `read()` and `transaction()` instead of `connect()` and `close()`.

Keep `connections_opened` counting inside `connect()`. The tests use it.

The tests in `test_connection_reuse.py` check three things: 100 requests open at most 8 connections; 64 concurrent creates still produce 64 rows; and a failed transaction does not leak into the next user of that connection.

- [ ] `test_connection_reuse.py` passes, and `./lab test` still passes

## Stage 4. Measure and explain (40 min)

```bash
python3 labs/03-latency/bench.py --quick --save
```

After the change, on the same laptop:

```text
HTTP GET /healthz over loopback                 106.0 us    139.2 us    224.0 us    608.9 us
HTTP POST /v1/call-sessions                      585.5 us    752.6 us     3.63 ms     4.05 ms
SQLite connections opened by CallHub during the HTTP rows: 2
```

The median health check fell from 649 us to 106 us. Creating a call fell from 1.75 ms to 0.59 ms.

Now the voice pipeline:

```bash
python3 labs/03-latency/voice_pipeline.py
python3 labs/03-latency/voice_pipeline.py --scenario baseline --stages
```

```text
scenario                                                        p50      p95      p99
baseline                                                       1578     2162     2511
shorter silence wait (500 to 300 ms)                           1378     1962     2311
faster translation model (half the time)                       1505     2058     2391
streaming speech out (first audio, not whole sentence)         1154     1573     1840
closer region (network halves)                                 1533     2116     2466
```

Answer in your results file:

1. Which change helps callers most, at p50 and at p95? Why that one?
2. The stage p95s add up to 2,591 ms, but the turn's p95 is 2,162 ms. Why?
3. Name one stage whose number you would most want to measure for real, and how.

**What this does not prove:**

- Anything about a real translation product. The pipeline numbers are assumptions.
- That the pool helps under heavy concurrency. Each request still waits for SQLite's single writer.
- That 106 us matters to a user. Over a real network, 650 us is small. It matters for capacity: the same machine serves more requests.

- [ ] I wrote `results/03-latency.md` with before and after numbers, the machine, and the three answers

## Stage 5. Save it to Git (10 min)

```bash
./lab check 03
git status
git add -A
git status
git commit -m "Module 3: percentiles and connection reuse"
git push -u origin module-03-latency
gh pr create --fill --base main
```

The second `git status` should list your work (labs/03-latency/stats.py, platform/db.py, results/03-latency.json and .md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: the tail under fan-out (45 min)

Tests: `tests/module03/test_tail_challenge.py`. Implement `labs/03-latency/tail.py`:

- `p_any_slow(p_slow, n)`: the chance that at least one of n backends is slow.
- `simulate_fanout(n, trials, draw, rng, hedge_after_ms=None)`: each request waits for the slowest of n backends. With hedging, a backend that has not answered by `hedge_after_ms` gets a second copy sent at that moment.

Then use it: backends answer in 10 ms, except 1% that take 1,000 ms. With 100 backends, what is the request p99 without hedging, and with a hedge after 50 ms? How many extra requests does hedging send? When would hedging make things worse?

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 03
git add -A
git status
git commit -m "Module 3 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
