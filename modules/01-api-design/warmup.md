# Module 1 warm-up: rebuild modules 0 to 0 first

**Time: about 8 min.** 1 rep, then module 1's lab.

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
git stash push -u -m "before warm-up 01"
```

## Step 2. Start a throwaway branch from the untouched course (1 min)

```bash
git switch -c warmup-01 course-start
git log --oneline -1
```

Every earlier module is unsolved again on this branch. Your real work on `main` is untouched.

## Step 3. The reps, in order

| Rep | Module | Target | Repeat number |
|---|---|---|---|
| 0 | Git | 8 min | 1 |

### Rep 0: Git (target 8 min)

> [!NOTE]
> **Twist for this round (repeat 1 of this module):** Make the commit on a side branch (`git switch -c notes`), then go back and merge it into your warm-up branch with `git merge --no-ff notes`. Read `git log --oneline --graph -5`.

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

## Step 4. Throw the warm-up away (2 min)

```bash
git switch main
git branch -D warmup-01
git stash list
```

If `git stash list` shows "before warm-up 01", bring your changes back with `git stash pop`.

Write down your total time. It should fall every round.

- [ ] Warm-up done, branch deleted, back on `main`

## Step 5. Start module 1

Open [the lab](lab.md) and begin at "Before you start".
