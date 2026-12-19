# Module 9 lab: find the ceiling, then stop accepting more than it can do

The load script starts its own fan-out service, so one terminal is enough.

**Time: about 4 hours in all.** Study guide 40 min, lab 2 h 5 min, challenge 40 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 3 h 23 min. Rebuild modules 0 to 8 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-09-capacity
```

## Stage 1. Run the baseline (15 min)

```bash
python3 labs/09-capacity/load.py --rates 10,20,30,40,60 --seconds 5
```

On the author's laptop, with the starter's unbounded queue:

```text
service: 8 workers x 1000/5 ms = 1600 deliveries/s ceiling; fan-out 50 -> 32 publishes/s ceiling
 pub/s  accepted   429s  deliv/s   depth    p99 ms  rss MB
    10        52      0      500     192       148      26
    20       100      0      998     192       242      27
    30       152      0     1346    1144       717      28
    40       204      0     1286    4726      2272      28
    60       304      0     1342   13210      4292      28
```

Read it row by row:

- Up to 20 publishes per second, deliveries keep up and the queue stays small.
- From 30, deliveries stop rising at about 1,340 per second. That is the ceiling.
- After that, every extra publish is still accepted. The queue and the wait grow without limit.

The printed ceiling says 1,600. The measured one is 1,340. Why? (Module 3, `time.sleep(0.001)`.)

- [ ] I can point at the row where the system went past its ceiling

## Stage 2. Trigger the problem properly (15 min)

Make it worse on purpose: 60 publishes per second for 20 seconds.

```bash
python3 labs/09-capacity/load.py --rates 60 --seconds 20
```

Watch `depth` and `p99 ms`. With an unbounded queue the wait keeps climbing as long as the overload lasts. Every message still arrives eventually; most arrive far too late to be useful.

```bash
./lab check 09
```

- [ ] I wrote down the depth and p99 after 20 seconds of 2x overload

## Stage 3. Implement admission control (45 min)

In `labs/09-capacity/admission.py`, rewrite `BoundedQueue`:

- Keep items in a `collections.deque`, guarded by a `threading.Condition`.
- `offer_many(items)`: if the items do not all fit under `max_depth`, count one rejection and return `False` at once. Otherwise add them all and `notify` waiting workers. All or nothing.
- `take(timeout)`: wait on the condition until there is an item, or raise `queue.Empty` after the timeout.
- `retry_after_seconds(drain_per_second)`: `ceil(depth / drain)`, at least 1. A rejected publisher should come back when the queue has drained.

The service already turns a `False` into `429 Too Many Requests` with your `Retry-After`.

- [ ] `BoundedQueueTest` and `ServiceUnderOverloadTest` pass

## Stage 4. Measure, pick the bound, explain (40 min)

Run the same steps again:

```bash
python3 labs/09-capacity/load.py --rates 10,20,30,40,60 --seconds 5
```

With the reference queue and the default `--max-depth 5000`:

```text
    40       204      0     1354    4460      2138      27
    60       146    158     1342    4991      3685      27
```

Bounded, but the bound is too big to be useful: 5,000 items at 1,340 a second is almost 4 seconds of waiting. Use Little's Law to choose a bound for a 500 ms promise, and try it:

```bash
python3 labs/09-capacity/load.py --rates 20,40,60 --seconds 5 --max-depth 700
```

```text
    20       100      0     1000     192       148      26
    40       145     59     1355     678       515      27
    60       134    170     1338     675       520      27
```

Under twice the capacity, p99 stays near 520 ms. The extra work gets a fast, honest 429 instead of a slow, silent delay.

Now find the next bottleneck. Raise the worker count and push harder:

```bash
python3 labs/09-capacity/load.py --workers 32 --rates 60,120,160 --seconds 4 --max-depth 2000
python3 labs/09-capacity/load.py --workers 128 --rates 120,240,400,500 --seconds 4 --max-depth 20000 --publishers 8 --save
```

On the author's laptop the ceiling moved with the workers: about 1,340 deliveries a second with 8, 5,440 with 32, 21,300 with 128. With 512 workers it passed 45,000 a second without hitting a limit. Find where your machine stops scaling, and what runs out (check CPU in Activity Monitor or `top`).

Answer in `results/09-capacity.md`, with the machine described:

1. What is the ceiling with 8 workers, and what sets it?
2. What bound did you choose for a 500 ms promise, and how did you calculate it?
3. What should a publisher do with a 429? What happens if it retries immediately?
4. Where did scaling stop on your machine, and what was the bottleneck there?

**What this does not prove:**

- Anything about real networks. The "delivery" is a sleep. Real deliveries have variable latency, failures and retries.
- Memory limits. Each queued item here is small; real payloads are not.
- Fairness. One busy publisher can still fill the whole queue. That is the challenge.

- [ ] `results/09-capacity.json` and `results/09-capacity.md` are written

## Stage 5. Save it to Git (10 min)

```bash
./lab check 09
git status
git add -A
git status
git commit -m "Module 9: bounded queue and 429s"
git push -u origin module-09-capacity
gh pr create --fill --base main
```

The second `git status` should list your work (labs/09-capacity/admission.py, results/09-capacity.json and .md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: fair queuing (40 min)

One tenant floods the queue with a broadcast. Another tenant's single "call waiting" sits behind 1,000 items.

Implement `FairQueue` in `admission.py`:

- `offer(tenant, item)`: each tenant has its own lane with its own limit. A full lane rejects only that tenant.
- `take()`: serve tenants in turn, round robin: one item from each tenant that has work, then around again.
- `depth(tenant=None)`: one lane, or the total.

The test floods one tenant with 1,000 items, adds 10 for another, and expects all 10 to come out within the next 20 takes.

Then explain: what does fairness cost the flooding tenant, and would you weight some tenants more than others?

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 09
git add -A
git status
git commit -m "Module 9 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
