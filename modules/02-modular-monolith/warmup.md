# Module 2 warm-up: rebuild modules 0 to 1 first

**Time: about 38 min.** 2 reps, then module 2's lab.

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
git stash push -u -m "before warm-up 02"
```

## Step 2. Start a throwaway branch from the untouched course (1 min)

```bash
git switch -c warmup-02 course-start
git log --oneline -1
```

Every earlier module is unsolved again on this branch. Your real work on `main` is untouched.

## Step 3. The reps, in order

| Rep | Module | Target | Repeat number |
|---|---|---|---|
| 0 | Git | 8 min | 2 |
| 1 | API design: safe retries | 30 min | 1 |

### Rep 0: Git (target 8 min)

> [!NOTE]
> **Twist for this round (repeat 2 of this module):** Commit a deliberate mistake in the notes first. Then undo it the safe way, with `git revert HEAD`, and explain why revert is safer than reset on a shared branch.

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
> **Twist for this round (repeat 1 of this module):** Before any code, draw the state table on paper: every row state and what `run()` does with it. Code from your drawing only.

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

## Step 4. Throw the warm-up away (2 min)

```bash
git switch main
git branch -D warmup-02
git stash list
```

If `git stash list` shows "before warm-up 02", bring your changes back with `git stash pop`.

Write down your total time. It should fall every round.

- [ ] Warm-up done, branch deleted, back on `main`

## Step 5. Start module 2

Open [the lab](lab.md) and begin at "Before you start".
