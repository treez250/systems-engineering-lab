# Module 15 lab: twenty requests, one balance, and replicas that lag

**Time: about 4 and a half hours in all.** Study guide 50 min, lab 2 h 30 min, challenge 45 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 5 h 48 min. Rebuild modules 0 to 14 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-15-transactions
```

## Stage 1. Run the baseline (15 min)

```bash
python3 labs/15-transactions/race.py --way naive
python3 labs/15-transactions/replication.py
```

On the author's laptop:

```text
way          spends ok  final balance  free credits  errors      ms
naive              500            740          4740       0     413
```

```text
{'reads': 16000, 'stale_own_writes': 4906, 'went_back_in_time': 3837, 'replica_share': 1.0, ...}
```

At most 100 spends of 10 credits fit in 1,000. Five hundred succeeded. And the replica router showed users their old data 4,906 times.

- [ ] I can explain, step by step, how two requests both spend the same 10 credits

## Stage 2. Find the gap (20 min)

Read `spend_naive` in `labs/15-transactions/credits.py`. Mark the exact line between which another request can change the balance. Then read `Router.read` in `replication.py` and say which two guarantees it breaks.

```bash
./lab check 15
```

- [ ] I marked the race window, and named the two broken guarantees

## Stage 3. Implement the fixes (1 h 15 min)

1. **`spend_atomic`:** one `UPDATE ... SET balance = balance - ? WHERE tenant = ? AND balance >= ?`. Return `cursor.rowcount == 1`.
2. **`spend_optimistic`:** read `balance, version`; if too low, return False; sleep `WORK_SECONDS` (the request's work); `UPDATE ... WHERE version = ?`; if one row changed, done; otherwise wait a random 0 to 2 ms and try again.
3. **`Router.read`:** the session must see at least `max(last_write_lsn, last_read_lsn)`. Pick at random among replicas whose `applied_lsn` is at least that; if none, use the primary. After the read, raise `last_read_lsn` to the version you returned.

```bash
./lab check 15
```

Stuck for more than 30 minutes? `./lab solution 15` shows the reference as a diff.

- [ ] `CreditsTest` and `ReplicationTest` pass

## Stage 4. Measure and explain (30 min)

```bash
python3 labs/15-transactions/race.py
python3 labs/15-transactions/replication.py
```

With the reference solution:

```text
way          spends ok  final balance  free credits  errors      ms
naive              500            740          4740       0     413
atomic             100              0             0       0     125
optimistic         100              0             0       0     158
```

```text
{'reads': 16000, 'stale_own_writes': 0, 'went_back_in_time': 0, 'replica_share': 0.256625, ...}
```

Answer in `results/15-transactions.md`:

1. Why is the atomic update faster than the optimistic one here? When would optimistic be the better choice?
2. The router now sends only 26% of reads to replicas. What would raise that, and what would each option cost? (Try changing `replica-near`'s lag from 30 ms to 5 ms.)
3. Azure Cosmos DB's default consistency level is "session". Which part of your router does that correspond to?

**What this does not prove:**

- SQLite runs one writer at a time, so it serializes the atomic updates for you. A server database runs them concurrently, and the atomic update is still correct there; the naive version is worse.
- Real replication lag varies, spikes under load, and can be minutes during a large backfill (module 8).

- [ ] Results file written

### Optional: the same race on real PostgreSQL (about 20 minutes)

Start module 4's database (`docker compose -f labs/04-postgres/docker-compose.yml up -d`), then:

```bash
python3 labs/15-transactions/oncall.py
```

Two agents are on call. Each transaction checks "at least one other agent is on call", then goes off call. Expected:

```text
isolation level     on call after  transactions failed   (the rule: at least 1 on call)
READ COMMITTED                  0                    0   rule broken
REPEATABLE READ                 0                    0   rule broken
SERIALIZABLE                    1                    1   rule held
```

That is write skew: each transaction changed a different row, so neither saw a conflict. Only SERIALIZABLE catches it, by failing one transaction, which the app must then retry.

Stop the database afterwards: `docker compose -f labs/04-postgres/docker-compose.yml down -v`.

### Optional: on Azure (about 30 minutes, small cost while it runs)

This creates a real server in your Azure subscription. It costs money for every hour it exists, so the last step deletes it. Pick a server name that is unique across Azure.

```bash
az login
az group create --name rg-lab15 --location eastus2
read -s PGPASS
az postgres flexible-server create --resource-group rg-lab15 --name <your-unique-name> --location eastus2 \
  --tier Burstable --sku-name Standard_B1ms --storage-size 32 --version 17 \
  --admin-user labadmin --admin-password "$PGPASS" --public-access "$(curl -s https://api.ipify.org)" --yes
```

`--tier Burstable --sku-name Standard_B1ms` is the smallest size; without them the default is a much larger General Purpose server. `--public-access` opens the firewall to your current IP address only.

```bash
export LAB_PG_DSN="postgresql://labadmin:$PGPASS@<your-unique-name>.postgres.database.azure.com:5432/postgres?sslmode=require"
python3 labs/15-transactions/oncall.py
az group delete --name rg-lab15 --yes --no-wait
```

The results match your laptop: isolation is PostgreSQL's, wherever it runs. Make sure the delete finished before you close the terminal (`az group exists --name rg-lab15` prints `false`).

## Stage 5. Save it to Git (10 min)

```bash
./lab check 15
git status
git add -A
git status
git commit -m "Module 15: lost updates and replica routing"
git push -u origin module-15-transactions
gh pr create --fill --base main
```

The second `git status` should list your work (labs/15-transactions/credits.py, replication.py, results/15-transactions.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: stop write skew at every isolation level (45 min)

Edit `labs/15-transactions/oncall_fix.sql` so the rule holds even under READ COMMITTED. Hint: lock the rows the rule depends on, so the second transaction must wait for the first and then sees the truth. Re-check the rule inside the `UPDATE` itself.

```bash
python3 labs/15-transactions/oncall.py --fix labs/15-transactions/oncall_fix.sql
./lab check 15
```

The check runs only while PostgreSQL is reachable. Target: every level says "rule held". Then explain why under REPEATABLE READ one transaction still fails, and what the app must do about it.

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 15
git add -A
git status
git commit -m "Module 15 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
