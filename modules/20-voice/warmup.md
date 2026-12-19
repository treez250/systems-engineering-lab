# Module 20 warm-up: rebuild modules 0 to 19 first

**Time: about 7 h 43 min.** 20 reps, then module 20's lab.

Before this module you rebuild every earlier module from the untouched starter code, from memory, in order. Each rep has a twist that changes every round, so you cannot replay the same keystrokes: you have to work it out. The whole system is explained in [the rep ladder](../LADDER.md).

Three rules:

1. Do not look at your earlier code or the solutions while you rebuild.
2. Every rep ends with its checks passing, your answer said out loud, and a commit.
3. Stuck for twice the target time: open that module's lab, finish, and redo the rep at the end of the round.

## Step 1. Save where you are (1 min)

```bash
git status
```

If it lists changes, keep them safe before you switch branches:

```bash
git stash push -u -m "before warm-up 20"
```

## Step 2. Start a throwaway branch from the untouched course (1 min)

```bash
git switch -c warmup-20 course-start
git log --oneline -1
```

Every earlier module is unsolved again on this branch. Your real work on `main` is untouched.

## Step 3. The reps, in order

| Rep | Module | Target | Repeat number |
|---|---|---|---|
| 0 | Git | 8 min | 20 |
| 1 | API design: safe retries | 30 min | 19 |
| 2 | Modular monolith: boundaries | 25 min | 18 |
| 3 | Latency: percentiles and connection reuse | 20 min | 17 |
| 4 | PostgreSQL performance: indexes | 20 min | 16 |
| 5 | SLOs: the burn-rate calculator | 15 min | 15 |
| 6 | Chaos: timeouts, retries, circuit breaker | 35 min | 14 |
| 7 | Incidents: block the bad config | 25 min | 13 |
| 8 | Live migrations: expand, dual write, backfill | 25 min | 12 |
| 9 | Capacity: admission control | 15 min | 11 |
| 10 | Boring stack: backup and restore | 25 min | 10 |
| 11 | Cloud costs: the model | 15 min | 9 |
| 12 | Tailscale: NAT traversal | 25 min | 8 |
| 13 | Databases: five kinds of store | 30 min | 7 |
| 14 | Storage engine: LogKV | 35 min | 6 |
| 15 | Transactions: credits and replicas | 20 min | 5 |
| 16 | Documents: CallHub on MongoDB | 25 min | 4 |
| 17 | Cache and queue | 25 min | 3 |
| 18 | Security: five fixes | 25 min | 2 |
| 19 | Deploys: graceful shutdown and canary | 20 min | 1 |

### Rep 0: Git (target 8 min)

> [!NOTE]
> **Twist for this round (repeat 20 of this module):** Commit a deliberate mistake in the notes first. Then undo it the safe way, with `git revert HEAD`, and explain why revert is safer than reset on a shared branch.

Files you will change: `results/00-git.md`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module00.test_git.GitTest
   ```

3. Write `results/00-git.md` from memory, three short sections: what a commit is, why each module gets its own branch, and what must never be committed.
4. Run `git status` and read it. Only your notes file should be listed.
5. Stage only that file with `git add results/00-git.md`, run `git status` again, then commit it.
6. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module00.test_git.GitTest
   ```

7. Stop the timer. Say your answer out loud: **Why does every module get its own branch instead of committing straight to main?**

   <details>
   <summary>Then check it</summary>

   A branch keeps unfinished work away from main, so main always works. It also gives you one pull request per module to review, and a clean way to throw work away, exactly like this warm-up branch.

   </details>

8. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 00"
   ```

Stuck for twice the target time? Open [the module 0 lab](../00-git/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 0 done

### Rep 1: API design: safe retries (target 30 min)

> [!NOTE]
> **Twist for this round (repeat 19 of this module):** Before any code, draw the state table on paper: every row state and what `run()` does with it. Code from your drawing only.

Files you will change: `apps/callhub/callhub/platform/idempotency.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module01.test_idempotency.IdempotencyTest tests.module01.test_idempotency.RestartTest
   ```

3. Open `apps/callhub/callhub/platform/idempotency.py` and read the contract at the top. You will replace the body of `run()` and keep its signature.
4. No key: run the operation in one transaction, as the starter does.
5. Phase 1, claim, in its own transaction: look up the key for this tenant. Handle every case: expired row (delete it, carry on), no row (insert one marked in progress, with a lock time and an expiry), a different request body (400, key reused), completed (replay the saved status and body with the Idempotent-Replayed header), in progress and fresh (409 with Retry-After), in progress and stale (take it over).
6. Phase 2, work, in a second transaction: run the operation, then mark the key row completed with the response status and body.
7. Failure: if phase 2 raises anything, delete the in-progress row in a new transaction, then re-raise.
8. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module01.test_idempotency.IdempotencyTest tests.module01.test_idempotency.RestartTest
   ```

9. Stop the timer. Say your answer out loud: **Why must the claim commit in its own transaction before the work starts?**

   <details>
   <summary>Then check it</summary>

   So a second request with the same key sees the in-progress row and gets a 409 instead of doing the work again. If claim and work were one transaction, the claim stays invisible until commit and both racing requests create a call.

   </details>

10. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 01"
   ```

Stuck for twice the target time? Open [the module 1 lab](../01-api-design/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 1 done

### Rep 2: Modular monolith: boundaries (target 25 min)

> [!NOTE]
> **Twist for this round (repeat 18 of this module):** After it passes, say out loud what would break in billing if calls renamed a column, before and after your fix.

Files you will change: `tools/archcheck.py`, `apps/callhub/callhub/calls/service.py`, `apps/callhub/callhub/billing/public.py`, `apps/callhub/callhub/billing/usage.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module02.test_boundaries.CheckerTest tests.module02.test_boundaries.CallHubBoundaryTest
   ```

3. Open `tools/archcheck.py`. `imports_in()` is done. Write `find_violations()`: walk every `.py` file under the package, skip the composition-root files, take the importing module from the first folder name, and for each import of another module record a forbidden violation (not in its allowed list) or a private violation (allowed, but not that module's public part and the module is not open). Return them sorted by file, line and name.
4. Run `python3 tools/archcheck.py` and read the violations it finds in CallHub.
5. In `calls/service.py`, remove the billing import. When a call completes, publish a `call_session.completed` event with the tenant, the call session id and the duration.
6. In `billing/public.py`, inside `register_routes(app)`, subscribe to that event and record usage.
7. In `billing/usage.py`, count calls from billing's own `usage_records` table, not from `call_sessions`.
8. Run the checker again: it must print 0 violations because the code changed, not because you loosened the rules.
9. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module02.test_boundaries.CheckerTest tests.module02.test_boundaries.CallHubBoundaryTest
   ```

10. Stop the timer. Say your answer out loud: **Why publish an event instead of calling billing directly?**

   <details>
   <summary>Then check it</summary>

   Calls no longer knows billing exists. Billing can change, be slow or be split into its own service without touching calls, and new listeners can subscribe without changing the publisher.

   </details>

11. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 02"
   ```

Stuck for twice the target time? Open [the module 2 lab](../02-modular-monolith/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 2 done

### Rep 3: Latency: percentiles and connection reuse (target 20 min)

> [!NOTE]
> **Twist for this round (repeat 17 of this module):** Before running the tests, write down the exact value that `99.9 / 100 * 1000` gives in floating point, and how your code avoids the trap.

Files you will change: `labs/03-latency/stats.py`, `apps/callhub/callhub/platform/db.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module03.test_connection_reuse.ConnectionReuseTest tests.module03.test_stats.PercentileTest tests.module03.test_stats.ToolsUseYourStatsTest
   ```

3. In `labs/03-latency/stats.py`, write `percentile`, then `summarize`, then `histogram`. The rules are in the docstrings. Watch the floating point trap at p99.9.
4. In `apps/callhub/callhub/platform/db.py`, give `Database` a small last-in-first-out queue of idle connections (8 is plenty).
5. `_acquire()`: take an idle connection, or open a new one if none is idle.
6. `_release(conn)`: roll back any open transaction, then put it back, or close it if the queue is full.
7. Use acquire and release in `read()` and `transaction()`. Keep the connection counter inside `connect()`.
8. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module03.test_connection_reuse.ConnectionReuseTest tests.module03.test_stats.PercentileTest tests.module03.test_stats.ToolsUseYourStatsTest
   ```

9. Stop the timer. Say your answer out loud: **Why does reusing connections cut /healthz latency so much when the query itself takes 2 microseconds?**

   <details>
   <summary>Then check it</summary>

   Opening a connection costs far more than the query. The time was in setup and teardown on every request, so keeping connections open removes most of it.

   </details>

10. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 03"
   ```

Stuck for twice the target time? Open [the module 3 lab](../03-latency/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 3 done

### Rep 4: PostgreSQL performance: indexes (target 20 min)

> [!NOTE]
> **Twist for this round (repeat 16 of this module):** Do it with three indexes instead of four, if you can, and say what you gave up.

Files you will change: `labs/04-postgres/fixes.sql`.

Needs: Docker running. The database container keeps running between reps.

1. Start a timer. Then get the database ready:

   ```bash
   docker compose -f labs/04-postgres/docker-compose.yml up -d
   labs/04-postgres/psql.sh < labs/04-postgres/schema.sql
   labs/04-postgres/psql.sh -v rows=500000 < labs/04-postgres/seed.sql
   ```

2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module04.test_plans.IndexTest
   ```

3. Read the five queries in `labs/04-postgres/queries.sql` again and, for each, write down which columns it filters and sorts on.
4. In `labs/04-postgres/fixes.sql`, write at most four indexes that serve all five queries. One must be a partial index (for Q2). Q3 must be answerable from the index alone. Put a comment above each index naming the queries it serves.
5. End the file with a statement that refreshes statistics and the visibility map for `call_sessions`.
6. Apply it: `labs/04-postgres/psql.sh < labs/04-postgres/fixes.sql`.
7. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module04.test_plans.IndexTest
   ```

8. Stop the timer. Say your answer out loud: **Why not just add an index for every query?**

   <details>
   <summary>Then check it</summary>

   Every index has to be updated on every insert and update, and takes space and memory. The goal is the fewest indexes that serve the real queries.

   </details>

9. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 04"
   ```

Stuck for twice the target time? Open [the module 4 lab](../04-postgres-performance/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 4 done

### Rep 5: SLOs: the burn-rate calculator (target 15 min)

> [!NOTE]
> **Twist for this round (repeat 15 of this module):** Explain, with numbers, why a 40-second fault does not fire the fast-burn page.

Files you will change: `labs/05-slo/slo.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module05.test_slo.SliTest tests.module05.test_slo.AlertTest
   ```

3. In `labs/05-slo/slo.py`, write `availability`: the share of good events.
4. Write `latency`: the share of events under the threshold.
5. Write `error_budget`: how much of the allowed bad share is used.
6. Write `burn_rate`: how fast the budget is being spent compared with the allowed rate.
7. Write `firing_alerts`: each window covers events with `now - window * time_scale < ts <= now`, and a rule fires only when both of its windows burn faster than its threshold.
8. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module05.test_slo.SliTest tests.module05.test_slo.AlertTest
   ```

9. Stop the timer. Say your answer out loud: **Why does each alert rule need two windows, a long one and a short one?**

   <details>
   <summary>Then check it</summary>

   The long window proves the problem is big enough to matter. The short window proves it is still happening, so the page stops soon after the problem ends instead of firing for an hour.

   </details>

10. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 05"
   ```

Stuck for twice the target time? Open [the module 5 lab](../05-slos/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 5 done

### Rep 6: Chaos: timeouts, retries, circuit breaker (target 35 min)

> [!NOTE]
> **Twist for this round (repeat 14 of this module):** Draw the breaker's state diagram on paper with every transition labelled, and code from the drawing.

Files you will change: `apps/callhub/callhub/calls/provider.py`, `apps/callhub/callhub/platform/resilience.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module06.test_resilience.BackoffTest tests.module06.test_resilience.RetryTest tests.module06.test_resilience.BreakerTest tests.module06.test_resilience.DialerTest
   ```

3. In `apps/callhub/callhub/calls/provider.py`, give the HTTP carrier client a 2-second timeout and turn on sending an idempotency key.
4. In `platform/resilience.py`, write `backoff_delay` with full jitter: a random fraction of the capped exponential delay.
5. Write `retry`: call the function; on an exception, re-raise if it was the last attempt, if it is not retryable, or if the circuit is open; otherwise sleep the backoff and try again. Never sleep after the last attempt.
6. Write the circuit breaker with three states. Closed: count failures in a row, a success resets the count, open at the threshold. Open: refuse without calling until the reset time passes, then half open. Half open: let one call through; success closes, failure opens again.
7. Use the injected clock and random function everywhere, never the real ones.
8. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module06.test_resilience.BackoffTest tests.module06.test_resilience.RetryTest tests.module06.test_resilience.BreakerTest tests.module06.test_resilience.DialerTest
   ```

9. Stop the timer. Say your answer out loud: **Why is the 2-second timeout the most important change in this module?**

   <details>
   <summary>Then check it</summary>

   Without a timeout, one slow carrier ties up every worker waiting forever, and nothing else (retries, breaker) gets a chance to act. A timeout turns a hang into an error you can handle.

   </details>

10. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 06"
   ```

Stuck for twice the target time? Open [the module 6 lab](../06-chaos/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 6 done

### Rep 7: Incidents: block the bad config (target 25 min)

> [!NOTE]
> **Twist for this round (repeat 13 of this module):** Write the `reload()` guard first, with `problems()` returning an empty list, then build up the checks.

Files you will change: `apps/callhub/callhub/routing/validate.py`, `apps/callhub/callhub/routing/rules.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module07.test_validation.ValidateTest tests.module07.test_validation.LiveReloadTest tests.module07.test_validation.DeployTest
   ```

3. In `apps/callhub/callhub/routing/validate.py`, write `problems(raw)`. Check the shape first: an integer version of at least 1, a rules list, and each rule with a string name, pattern and queue.
4. Add: rule names are unique, and queue names match the allowed pattern.
5. Add: every pattern compiles.
6. Add: every pattern is fast on hostile input. Run the patterns in a child process with a time limit, kill it if it runs over, and have the child print which pattern it is on so you can name the culprit. Feed it long runs of letters that end in a way that makes the match fail.
7. In `routing/rules.py`, make `reload()` run `problems()` first. If there are problems, keep the last good rules and record the error.
8. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module07.test_validation.ValidateTest tests.module07.test_validation.LiveReloadTest tests.module07.test_validation.DeployTest
   ```

9. Stop the timer. Say your answer out loud: **Why can you not time `re.search` in the same process to catch a slow pattern?**

   <details>
   <summary>Then check it</summary>

   A runaway regular expression never returns, and Python cannot interrupt it from inside. Only a separate process can be killed when it runs over the limit.

   </details>

10. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 07"
   ```

Stuck for twice the target time? Open [the module 7 lab](../07-incidents/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 7 done

### Rep 8: Live migrations: expand, dual write, backfill (target 25 min)

> [!NOTE]
> **Twist for this round (repeat 12 of this module):** After the tests pass, explain why the backfill uses a checkpoint and what happens if it crashes mid-batch.

Files you will change: `apps/callhub/callhub/migrations/0008_destination_columns.sql`, `apps/callhub/callhub/calls/store.py`, `labs/08-migration/backfill.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module08.test_migration.ParseTest tests.module08.test_migration.ExpandAndDualWriteTest tests.module08.test_migration.BackfillTest
   ```

3. Expand: create migration `0008_destination_columns.sql` that adds the two new nullable destination columns, with no default.
4. Dual write: in `calls/store.py`, add the parse and compose helpers, write the new columns on insert when the write mode is `both`, read from them in `to_json()` when the read mode is `new` and the row has a type, and add them to the column list.
5. Backfill: in `labs/08-migration/backfill.py`, write `parse_destination`, `compose_destination`, `backfill_batch` and `verify`. Update only rows where the new type is still empty, so live writes are never overwritten and a re-run is harmless.
6. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module08.test_migration.ParseTest tests.module08.test_migration.ExpandAndDualWriteTest tests.module08.test_migration.BackfillTest
   ```

7. Stop the timer. Say your answer out loud: **Why must the backfill update only rows where the new column is still empty?**

   <details>
   <summary>Then check it</summary>

   Live traffic is already writing both shapes. If the backfill overwrote those rows it could replace fresh data with an older parse, and the filter also makes re-runs and crash recovery harmless.

   </details>

8. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 08"
   ```

Stuck for twice the target time? Open [the module 8 lab](../08-live-migrations/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 8 done

### Rep 9: Capacity: admission control (target 15 min)

> [!NOTE]
> **Twist for this round (repeat 11 of this module):** Explain, before coding, why `offer_many` must be all or nothing for a batch that belongs together.

Files you will change: `labs/09-capacity/admission.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module09.test_backpressure.BoundedQueueTest tests.module09.test_backpressure.ServiceUnderOverloadTest
   ```

3. In `labs/09-capacity/admission.py`, rewrite `BoundedQueue` to keep items in a deque guarded by a condition variable.
4. `offer_many(items)`: all or nothing. If they do not all fit under the maximum depth, count one rejection and return False at once. Otherwise add them all and wake waiting workers.
5. `take(timeout)`: wait until there is an item, or raise `queue.Empty` after the timeout.
6. `retry_after_seconds(drain_per_second)`: the time for the queue to drain, rounded up, at least 1.
7. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module09.test_backpressure.BoundedQueueTest tests.module09.test_backpressure.ServiceUnderOverloadTest
   ```

8. Stop the timer. Say your answer out loud: **Why is rejecting work with a 429 better than accepting all of it?**

   <details>
   <summary>Then check it</summary>

   An unbounded queue grows until every request waits too long and times out, so nobody gets served. Rejecting early keeps latency low for the work you accept and tells clients when to come back.

   </details>

9. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 09"
   ```

Stuck for twice the target time? Open [the module 9 lab](../09-capacity/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 9 done

### Rep 10: Boring stack: backup and restore (target 25 min)

> [!NOTE]
> **Twist for this round (repeat 10 of this module):** Write `restore()` first, then `backup()`: restore is what you actually need on a bad day.

Files you will change: `tools/backup.py`, `tools/restore.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module10.test_backup_restore.BackupRestoreTest tests.module10.test_backup_restore.DependencyBudgetTest
   ```

3. In `tools/backup.py`, write `backup()`: name the files by UTC time with milliseconds, open the source read-only, copy it with SQLite's backup API into a `.partial` file, switch the copy's journal mode to DELETE, read its row counts and schema versions, close both, rename to the final name, then write the manifest (file, sha256, bytes, created_at, schema versions, row counts) through a temporary name too.
4. Write `prune()`: keep only the newest N backups, deleting each snapshot together with its manifest.
5. In `tools/restore.py`, write `restore()`: check the sha256, refuse an existing target unless forced, copy to a staging name, run the integrity check and compare row counts, delete stale `-wal` and `-shm` files next to the target, then move the staging file into place. Raise `RestoreError` with a clear reason at the first failed check.
6. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module10.test_backup_restore.BackupRestoreTest tests.module10.test_backup_restore.DependencyBudgetTest
   ```

7. Stop the timer. Say your answer out loud: **Why write to a `.partial` name and rename at the end?**

   <details>
   <summary>Then check it</summary>

   A rename is atomic. If the backup crashes halfway, the half-written file still has the `.partial` name and can never be mistaken for a finished backup.

   </details>

8. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 10"
   ```

Stuck for twice the target time? Open [the module 10 lab](../10-boring-stack/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 10 done

### Rep 11: Cloud costs: the model (target 15 min)

> [!NOTE]
> **Twist for this round (repeat 9 of this module):** After the tests pass, change one assumption by hand so the answer flips, and say which one you chose and why.

Files you will change: `labs/11-cost/model.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module11.test_cost_model.ModelTest
   ```

3. In `labs/11-cost/model.py`, write `servers_needed`: per site, peak with headroom turned into servers, times sites, plus spares. Round before taking the ceiling.
4. Write `cloud_monthly`: compute on the average load, managed database, storage, egress and people, with the premium for two or more sites.
5. Write `dedicated_monthly`: rented servers for the peak, bandwidth above the included quota, storage, people and migration spread over its months.
6. Write `owned_monthly`: servers including spares priced over their life, colocation, transit, storage, people and migration.
7. Write `recommend`: the cheapest option and all three totals.
8. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module11.test_cost_model.ModelTest
   ```

9. Stop the timer. Say your answer out loud: **Why does the cloud price compute on the average load, but owned servers on the peak?**

   <details>
   <summary>Then check it</summary>

   In the cloud you can scale down and pay for roughly what you use. Servers you own or rent must exist for the peak all month, whether or not they are busy.

   </details>

10. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 11"
   ```

Stuck for twice the target time? Open [the module 11 lab](../11-cloud-costs/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 11 done

### Rep 12: Tailscale: NAT traversal (target 25 min)

> [!NOTE]
> **Twist for this round (repeat 8 of this module):** Before running the simulator, predict which network pairs end up direct and which stay on the relay.

Files you will change: `labs/12-mesh/traversal.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module12.test_traversal.MatrixTest tests.module12.test_traversal.ResilienceTest tests.module12.test_traversal.RuleTest
   ```

3. In `labs/12-mesh/traversal.py`, relay first: `route()` returns relay once the peer is known, and nothing before.
4. Ping every candidate: every 100 ms for 5 s after new endpoints arrive, send a probe with a fresh transaction id to each, and remember when you sent it.
5. Answer pings: on a probe, send a pong with the same id back, add the sender to your candidates, and if you have no direct path yet, ping the sender straight back.
6. Switch on a pong: look up the id, record the round trip for that address, and pick the live address with the lowest round trip.
7. Keepalive and fallback: with a direct path, ping only it every 500 ms; if it has not answered for 1.5 s, forget it, go back to the relay and search again.
8. Slow retries: after the 5-second search, keep pinging every 2 s.
9. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module12.test_traversal.MatrixTest tests.module12.test_traversal.ResilienceTest tests.module12.test_traversal.RuleTest
   ```

10. Stop the timer. Say your answer out loud: **Why start on the relay before trying a direct path?**

   <details>
   <summary>Then check it</summary>

   The relay always works, so the connection is usable at once. Direct paths are found in the background and only replace the relay when a pong proves they work.

   </details>

11. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 12"
   ```

Stuck for twice the target time? Open [the module 12 lab](../12-tailscale/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 12 done

### Rep 13: Databases: five kinds of store (target 30 min)

> [!NOTE]
> **Twist for this round (repeat 7 of this module):** Do the five stores in reverse order.

Files you will change: `labs/13-databases/stores.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module13.test_stores.StoreTest tests.module13.test_stores.CacheTest
   ```

3. Search: `build_search_index` creates a full-text index over the transcripts, and `search` queries it, quoting each word so user text can never become query syntax.
4. Graph: `within_hops` in one recursive query, starting from the number at depth 0 and joining contacts while depth is below the limit, without repeating the walk.
5. Rollup: `build_rollup` creates one row per queue per day, and `minutes_by_queue` reads only that table.
6. Cache: `TTLCache` keeps entries with an expiry time, drops expired ones on read, moves hits to the end, and evicts from the front past the maximum size.
7. Vectors: `embed` averages the known word vectors and scales to length 1, `cosine` is the dot product over both lengths, and `top_k` ranks every document.
8. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module13.test_stores.StoreTest tests.module13.test_stores.CacheTest
   ```

9. Stop the timer. Say your answer out loud: **Why use a rollup table instead of summing the raw calls every time?**

   <details>
   <summary>Then check it</summary>

   Summing raw rows reads every call on every request. A rollup does that work once and answers from a tiny table, trading a little freshness and storage for much faster reads.

   </details>

10. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 13"
   ```

Stuck for twice the target time? Open [the module 13 lab](../13-databases/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 13 done

### Rep 14: Storage engine: LogKV (target 35 min)

> [!NOTE]
> **Twist for this round (repeat 6 of this module):** Write compact first and get it passing, then the rest.

Files you will change: `labs/14-storage-engine/kvstore.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module14.test_kvstore.LogKVTest
   ```

3. Open: open the file for appending and reading, and keep an in-memory index from key to offset and size.
4. put: seek to the end, note the offset, write the encoded record, flush, fsync only when asked, and update the index.
5. get: look up the offset, read the record, check its CRC, return the value.
6. delete: append a tombstone and remove the key from the index.
7. Recovery on open: read the whole file, walk the records, stop at the first record that runs past the end or fails its CRC, truncate there, and let later records for a key replace earlier ones.
8. compact: write every live record to a new file, fsync it, replace the data file atomically, reopen and rebuild. Delete any leftover compaction file on open.
9. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module14.test_kvstore.LogKVTest
   ```

10. Stop the timer. Say your answer out loud: **Why stop at the first bad CRC during recovery instead of skipping it and reading on?**

   <details>
   <summary>Then check it</summary>

   A bad record means the write was torn by a crash. Everything after it was written later and may be garbage too. Truncating there keeps every record that was fully written and nothing that was not.

   </details>

11. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 14"
   ```

Stuck for twice the target time? Open [the module 14 lab](../14-storage-engine/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 14 done

### Rep 15: Transactions: credits and replicas (target 20 min)

> [!NOTE]
> **Twist for this round (repeat 5 of this module):** Before running the tests, explain step by step how two naive requests both spend the same 10 credits.

Files you will change: `labs/15-transactions/credits.py`, `labs/15-transactions/replication.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module15.test_transactions.CreditsTest tests.module15.test_transactions.ReplicationTest
   ```

3. `spend_atomic`: one conditional UPDATE that spends only if the balance is high enough, and returns whether exactly one row changed.
4. `spend_optimistic`: read the balance and version, stop if too low, do the request's work, then update only if the version is unchanged. If nothing changed, wait a random short time and try again.
5. `Router.read`: the session must see at least the newest of its last write and last read. Pick at random among replicas that have applied that far, or use the primary if none has. After the read, raise the session's last-read mark.
6. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module15.test_transactions.CreditsTest tests.module15.test_transactions.ReplicationTest
   ```

7. Stop the timer. Say your answer out loud: **Why does one conditional UPDATE fix the double spend?**

   <details>
   <summary>Then check it</summary>

   The check and the change happen in one statement that the database runs atomically, so no other request can slip in between reading the balance and writing it.

   </details>

8. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 15"
   ```

Stuck for twice the target time? Open [the module 15 lab](../15-transactions/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 15 done

### Rep 16: Documents: CallHub on MongoDB (target 25 min)

> [!NOTE]
> **Twist for this round (repeat 4 of this module):** Write `minutes_by_queue` first; it is the one most people get wrong.

Files you will change: `labs/16-documents/docstore.py`.

Needs: Docker running, and the lab Python from `./lab venv` (create it once; it stays in `var/` across branches).

1. Start a timer. Then get the database ready:

   ```bash
   ./lab venv
   docker compose -f labs/16-documents/docker-compose.yml up -d
   ```

2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub var/venv/bin/python -m unittest tests.module16.test_docstore.DocStoreTest
   ```

3. `setup_validation`: drop the calls collection and create it again with a JSON schema validator for the required fields and the status values.
4. `create_indexes`: a compound index on tenant and newest first, and a TTL index on session expiry.
5. `recent_calls`: the newest N calls for one tenant.
6. `tenants_with_feature`: query the nested feature list with dot notation.
7. `minutes_by_queue`: an aggregation that matches the tenant and date range, groups by queue summing durations, and converts to minutes.
8. `add_event`: push an event onto the call's event list, keeping only the newest N.
9. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub var/venv/bin/python -m unittest tests.module16.test_docstore.DocStoreTest
   ```

10. Stop the timer. Say your answer out loud: **Why put events inside the call document instead of a separate collection?**

   <details>
   <summary>Then check it</summary>

   They are read together with the call, so one read returns everything. Capping the list keeps the document from growing without limit, which is the rule for embedding.

   </details>

11. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 16"
   ```

Stuck for twice the target time? Open [the module 16 lab](../16-documents/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 16 done

### Rep 17: Cache and queue (target 25 min)

> [!NOTE]
> **Twist for this round (repeat 3 of this module):** Explain what happens to a job if the worker crashes after `receive` and before `ack`.

Files you will change: `labs/17-cache-queue/cache.py`, `labs/17-cache-queue/jobqueue.py`.

Needs: Docker running for Redis, and the lab Python from `./lab venv`.

1. Start a timer. Then get the database ready:

   ```bash
   docker compose -f labs/17-cache-queue/docker-compose.yml up -d
   ```

2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub var/venv/bin/python -m unittest tests.module17.test_cache_queue.CacheTest tests.module17.test_cache_queue.QueueTest tests.module17.test_cache_queue.RedisTest
   ```

3. Cache hit: read the key and, if found, count a hit and return it.
4. Cache miss: count it, take a lock for this key, then look in the cache again inside the lock, because another request may have filled it while you waited.
5. Still missing: count a load, call the loader, and store the result with a time to live plus random jitter.
6. `invalidate`: delete the key.
7. Queue `receive`: in one immediate transaction, take the oldest visible message. If it has been delivered too many times, move it to the dead letters and look again. Otherwise hide it for the lock time, count the delivery, commit and return it.
8. `ack` deletes the message. `fail` makes it visible again at once.
9. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub var/venv/bin/python -m unittest tests.module17.test_cache_queue.CacheTest tests.module17.test_cache_queue.QueueTest tests.module17.test_cache_queue.RedisTest
   ```

10. Stop the timer. Say your answer out loud: **Why check the cache a second time inside the lock?**

   <details>
   <summary>Then check it</summary>

   While this request waited for the lock, the first request may have loaded the value. Without the second look, every waiting request would call the database again, which is the stampede you were preventing.

   </details>

11. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 17"
   ```

Stuck for twice the target time? Open [the module 17 lab](../17-cache-queue/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 17 done

### Rep 18: Security: five fixes (target 25 min)

> [!NOTE]
> **Twist for this round (repeat 2 of this module):** For each fix, name the attack it stops before you write it.

Files you will change: `labs/18-security/handlers.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module18.test_security.HandlerTest tests.module18.test_security.AttackTest
   ```

3. `search_calls`: placeholders for both the tenant and the pattern, with the user's `%` and `_` escaped and an ESCAPE clause.
4. `get_recording`: add the tenant to the query so one tenant cannot read another's recording.
5. `hash_password` and `verify_password`: a random 16-byte salt, PBKDF2 with SHA-256 at the set iterations, a stored string with algorithm, iterations, salt and hash, and a constant-time comparison on verify.
6. `verify_token`: refuse any algorithm but HS256, compare signatures in constant time, and refuse a missing or past expiry.
7. `RateLimiter`: a token bucket per key that refills over time up to its capacity, spends one token per request, and is guarded by a lock.
8. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module18.test_security.HandlerTest tests.module18.test_security.AttackTest
   ```

9. Stop the timer. Say your answer out loud: **Why salt passwords, and why a slow hash?**

   <details>
   <summary>Then check it</summary>

   A salt makes every hash unique, so one precomputed table cannot crack them all and equal passwords do not look equal. A slow hash makes each guess expensive, so stolen hashes take far longer to crack.

   </details>

10. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 18"
   ```

Stuck for twice the target time? Open [the module 18 lab](../18-security/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 18 done

### Rep 19: Deploys: graceful shutdown and canary (target 20 min)

> [!NOTE]
> **Twist for this round (repeat 1 of this module):** Write the canary first.

Files you will change: `apps/callhub/callhub/platform/lifecycle.py`, `labs/19-deploys/rollout.py`.

1. Start a timer.
2. Run the checks once and watch them fail, so you know what they test:

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module19.test_deploys.GracefulShutdownTest tests.module19.test_deploys.CanaryTest
   ```

3. In `platform/lifecycle.py`, make `install` register a SIGTERM handler. In the handler: return if already draining; set draining; start a thread that waits while requests are in flight (up to the grace period), then shuts the server down.
4. In `labs/19-deploys/rollout.py`, write the canary: for each step, set the traffic weights between v1 and v2, run the step's requests, and compute v2's error rate for that step.
5. If a step is above the allowed error rate, send all traffic back to v1 and report rolled back. After the last step, report promoted.
6. Run the checks again. Every test must say `ok`, and the last line must be exactly `OK`. `OK (skipped=...)` is not a pass: it means a database is not running. A failure message names the rule you missed.

   ```bash
   PYTHONPATH=apps/callhub python3 -m unittest tests.module19.test_deploys.GracefulShutdownTest tests.module19.test_deploys.CanaryTest
   ```

7. Stop the timer. Say your answer out loud: **Why wait for in-flight requests instead of exiting as soon as SIGTERM arrives?**

   <details>
   <summary>Then check it</summary>

   Exiting at once cuts off requests that are half done, and users see errors on every deploy. Waiting lets them finish while the load balancer stops sending new ones.

   </details>

8. Save the rep:

   ```bash
   git add -A
   git commit -m "Rep 19"
   ```

Stuck for twice the target time? Open [the module 19 lab](../19-deploys/lab.md), finish from its build stage, and put this rep on your redo list for the end of the round.

- [ ] Rep 19 done

## Step 4. Throw the warm-up away (2 min)

```bash
git switch main
git branch -D warmup-20
git stash list
```

If `git stash list` shows "before warm-up 20", bring your changes back with `git stash pop`.

Stop the databases the reps started, unless this module needs them:

```bash
docker compose -f labs/04-postgres/docker-compose.yml down
docker compose -f labs/16-documents/docker-compose.yml down
docker compose -f labs/17-cache-queue/docker-compose.yml down
```

Write down your total time. It should fall every round.

- [ ] Warm-up done, branch deleted, back on `main`

## Step 5. Start module 20

Open [the lab](lab.md) and begin at "Before you start".
