# Module 17 lab: a cache that protects the database, and a queue that never loses a job

**Time: about 5 hours in all.** Study guide 50 min, lab 2 h 45 min, challenge 45 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 6 h 33 min. Rebuild modules 0 to 16 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-17-cache-queue
```

## Stage 1. Run the baseline (10 min)

```bash
python3 labs/17-cache-queue/experiments.py
```

On the starter:

```text
cache stampede: 50 requests at once on a cold key -> 50 database queries (slowest request 26 ms)
warm reads: 200 more requests at 22,905.0 us each -> 200 more database queries
queue: not written yet (Module 17: implement receive())
```

The starter "cache" never stores anything: every request is a 20 ms database query.

- [ ] I can say how many database queries a cache should allow for these 250 requests

## Stage 2. Predict the failures (20 min)

Read the rules in `cache.py` and `jobqueue.py`. For each rule, write what goes wrong in production without it. For example, rule 3 of the cache: every key loaded at startup expires in the same second, and the database gets all of them at once.

Then read `handle()` in `experiments.py`: 10% of attempts crash without acking, and every hundredth job can never succeed. What should happen to each?

```bash
./lab check 17
```

- [ ] One sentence per rule, and my prediction for crashed and poison jobs

## Stage 3. Build them (1 h 30 min)

**Cache (`cache.py`):**

1. Hit: `backend.get(key)`; if found, count a hit and return `json.loads(...)`.
2. Miss: count it, then take a lock for this key (keep a dict of `threading.Lock` per key, guarded by one lock).
3. Inside the lock, look in the cache again: another thread may have loaded it while you waited.
4. Still missing: count a load, call `loader()`, store with `ttl * (1 + rng.uniform(0, jitter))`.
5. `invalidate`: `backend.delete(key)`.

**Queue (`jobqueue.py`):**

1. `receive`: in one `BEGIN IMMEDIATE` transaction, select the oldest message with `visible_at <= now`. If it has already been delivered `max_deliveries` times, move it to `dead_letters` and look again. Otherwise set `visible_at = now + lock_seconds`, add one to `deliveries`, commit, and return it.
2. `ack`: delete it.
3. `fail`: set `visible_at = now`.

Stuck for more than 30 minutes? `./lab solution 17` shows the reference as a diff.

- [ ] `CacheTest` and `QueueTest` pass

## Stage 4. Measure and explain (35 min)

```bash
python3 labs/17-cache-queue/experiments.py
```

With the reference solution:

```text
cache stampede: 50 requests at once on a cold key -> 1 database queries (slowest request 24 ms)
warm reads: 200 more requests at 1.4 us each -> 0 more database queries
queue: 500 jobs (5 poison), 4 workers, 10% of attempts crash -> 495 done once, 5 dead-lettered, 0 left, 568 attempts, 1.9 s
```

Now the same cache on real Redis:

```bash
./lab venv
docker compose -f labs/17-cache-queue/docker-compose.yml up -d
var/venv/bin/python labs/17-cache-queue/experiments.py --redis redis://127.0.0.1:6380/0
```

```text
cache stampede: 50 requests at once on a cold key -> 1 database queries (slowest request 47 ms)
warm reads: 200 more requests at 270.0 us each -> 0 more database queries
```

Answer in `results/17-cache-queue.md`:

1. A Redis read took 270 us, an in-process read 1.4 us. Why, and when is Redis still the right choice?
2. 568 attempts for 500 jobs. Where did the extra 68 come from, and why were 495 jobs still done exactly once?
3. Your single flight lives in one process. What happens with 20 app servers, and what would you do?
4. Which CallHub data would you cache, for how long, and how would you invalidate it?

**What this does not prove:**

- Anything about cache hit rates on real traffic: measure them in production.
- Multi-server stampedes: one process here.

Stop Redis afterwards: `docker compose -f labs/17-cache-queue/docker-compose.yml down`.

- [ ] Results file written

### Optional: on Azure (about 30 minutes, small cost while it runs)

**Service Bus queue,** with the same rules you just built:

```bash
az login
az group create --name rg-lab17 --location eastus2
az servicebus namespace create --resource-group rg-lab17 --name <your-unique-name> --location eastus2 --sku Basic
az servicebus queue create --resource-group rg-lab17 --namespace-name <your-unique-name> --name jobs \
  --lock-duration PT30S --max-delivery-count 5
```

In the Azure portal, open the queue's Service Bus Explorer: send a few messages, receive one in peek-lock mode and abandon it five times, then look in the dead-letter subqueue. Match each step to a rule in your `jobqueue.py`.

**Azure Managed Redis:** create the smallest size in the portal, copy the host, port and access key it shows, and point the experiment at it with a TLS URL (`rediss://`):

```bash
read -s REDIS_URL
var/venv/bin/python labs/17-cache-queue/experiments.py --redis "$REDIS_URL"
```

Delete everything when you are done (`az group delete --name rg-lab17 --yes --no-wait`, and the Redis resource group if you made one separately). Both bill by the hour.

## Stage 5. Save it to Git (10 min)

```bash
./lab check 17
git status
git add -A
git status
git commit -m "Module 17: cache and durable job queue"
git push -u origin module-17-cache-queue
gh pr create --fill --base main
```

The second `git status` should list your work (labs/17-cache-queue/cache.py, jobqueue.py, results/17-cache-queue.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: a replayable log (45 min)

Queues forget; logs remember. Implement `EventLog` and `ConsumerGroup` in `labs/17-cache-queue/eventlog.py` (its docstring has the rules): partition by a stable hash of the key, keep every event, and give each consumer group its own committed offset per partition, with `seek` to replay.

Then explain: billing found a bug and must re-bill last Tuesday. How does a log make that possible, when a queue would not? Which Azure service would you use?

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 17
git add -A
git status
git commit -m "Module 17 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
