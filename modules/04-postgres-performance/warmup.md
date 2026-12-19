# Module 4 warm-up: rebuild modules 0 to 3 first

**Time: about 1 h 23 min.** 4 reps, then module 4's lab.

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
git stash push -u -m "before warm-up 04"
```

## Step 2. Start a throwaway branch from the untouched course (1 min)

```bash
git switch -c warmup-04 course-start
git log --oneline -1
```

Every earlier module is unsolved again on this branch. Your real work on `main` is untouched.

## Step 3. The reps, in order

| Rep | Module | Target | Repeat number |
|---|---|---|---|
| 0 | Git | 8 min | 4 |
| 1 | API design: safe retries | 30 min | 3 |
| 2 | Modular monolith: boundaries | 25 min | 2 |
| 3 | Latency: percentiles and connection reuse | 20 min | 1 |

### Rep 0: Git (target 8 min)

> [!NOTE]
> **Twist for this round (repeat 4 of this module):** Make the commit on a side branch (`git switch -c notes`), then go back and merge it into your warm-up branch with `git merge --no-ff notes`. Read `git log --oneline --graph -5`.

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
> **Twist for this round (repeat 3 of this module):** Use the injected clock everywhere. Before running the tests, say which test would catch you if you called the system clock instead.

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
> **Twist for this round (repeat 2 of this module):** Write `find_violations()` with the sorting rule first and the violation rules second.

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
> **Twist for this round (repeat 1 of this module):** Write the connection pool first and the percentile math second.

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

## Step 4. Throw the warm-up away (2 min)

```bash
git switch main
git branch -D warmup-04
git stash list
```

If `git stash list` shows "before warm-up 04", bring your changes back with `git stash pop`.

Write down your total time. It should fall every round.

- [ ] Warm-up done, branch deleted, back on `main`

## Step 5. Start module 4

Open [the lab](lab.md) and begin at "Before you start".
