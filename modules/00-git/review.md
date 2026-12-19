# Module 0 review (15 min)

## Cheat sheet

```bash
git status                      # where am I, what changed? Run it constantly
git switch main && git pull     # start from the latest main
git switch -c module-NN-name    # a new branch for this module
git diff                        # what I changed
git add -A                      # stage everything not ignored
git commit -m "Why, not what"   # save a snapshot
git push -u origin <branch>     # first push of a branch (later: git push)
gh pr create --fill --base main # open a pull request
gh pr merge --merge --delete-branch
git log --oneline -10           # recent history
```

- One branch per module. `main` only gets finished, working modules.
- Check `git status` before every commit.
- Never commit secrets, `var/`, databases or `node_modules`.
- Pushed a secret by mistake? Change the secret at the service first, then clean up the repo.
- New repository: create it private, switch Actions off.

## Flashcards

<details><summary>What is the difference between git add, git commit and git push?</summary>

`add` puts changes in the staging area. `commit` saves a snapshot on your Mac. `push` sends commits to GitHub.

</details>

<details><summary>Why one branch per module?</summary>

`main` stays working, each pull request tells one story, and you can abandon a branch without harming anything.

</details>

<details><summary>You edited a file and want the last committed version back. Which command?</summary>

`git restore <file>`.

</details>

<details><summary>A bad commit is already pushed. Do you rewrite history or revert?</summary>

Revert: `git revert <commit>` adds a new commit that undoes it, without rewriting what others may already have.

</details>

<details><summary>What does .gitignore do, and what can it not do?</summary>

It stops Git from tracking matching files. It cannot remove a file that is already committed: use `git rm --cached <file>` for that.

</details>

<details><summary>What does -u do on the first push?</summary>

Links your local branch to the branch on GitHub, so later `git push` and `git pull` know where to go.

</details>

## Interview questions

**1. Walk me through how you contribute a change.**
Pull the latest main, branch, make small commits with clear messages, run the tests, push, open a pull request that explains the problem, the change and the evidence, address review, merge, delete the branch.

**2. Merge, squash or rebase?**
A merge commit keeps the branch's history. Squash makes one tidy commit per pull request. Rebase replays your commits on top of main for a straight history, but never rebase commits others already have. Teams pick one and stay consistent.

**3. You committed an API key. What do you do?**
Rotate the key at the provider first, because it must be treated as leaked. Then remove it from the repository and its history, and add the file to `.gitignore` so it cannot happen again.

## Explain it without notes

Draw the four places (working folder, staging, local repository, GitHub) and label the arrow between each with its command.
