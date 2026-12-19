# Module 0 lab: your first branch, commit and pull request

You practice on this repository, for real. At the end, `main` on GitHub has your first change in it.

**Time: about 2 hours in all.** Study guide 20 min, lab 1 h 35 min, review 15 min. Each stage below shows its own time.

**Warm-up first:** none. This is the first rung of [the rep ladder](../LADDER.md).



## Stage 1. Look around (10 min)

```bash
cd ~/systems-engineering-lab
git status
git log --oneline -5
git remote -v
git branch -a
```

What each tells you:

- `git status`: which branch you are on, and what has changed since the last commit. "nothing to commit, working tree clean" means everything is saved.
- `git log`: the snapshots so far, newest first.
- `git remote -v`: where `origin` points (your GitHub repository).
- `git branch -a`: every branch, here and on GitHub.

- [ ] I can say which branch I am on and what the last commit was

## Stage 2. Make your first change on a branch (15 min)

```bash
git switch main
git pull
git switch -c module-00-git
```

Create `results/00-git.md` with three short sections in your own words: what a commit is, why each module gets its own branch, and what must never be committed. Then fill in the module 0 row of the "My progress" table in `README.md`.

```bash
./lab check 00
```

It fails until your notes are committed.

- [ ] I am on the branch `module-00-git`, and both files are edited

## Stage 3. Save it, and open a pull request (20 min)

```bash
git status
git diff
git add -A
git status
git commit -m "Module 0: Git notes and progress table"
git push -u origin module-00-git
```

Read each `git status` before going on. The second one should list exactly `README.md` and `results/00-git.md` under "Changes to be committed". If anything else is there, take it back out with `git restore --staged <file>`.

`-u` on the first push links your branch to GitHub, so later you can just type `git push`.

```bash
gh pr create --fill --base main
gh pr view --web
```

On the pull request page, look at "Files changed". That page is what a reviewer sees.

- [ ] My pull request is open on GitHub

## Stage 4. Merge, and come back to main (15 min)

```bash
gh pr merge --merge --delete-branch
git switch main
git pull
git log --oneline -3
./lab check 00
```

Your commit and the merge are now on `main`, on GitHub. The check passes.

- [ ] `./lab check 00` passes on `main`

## Stage 5. Practice undoing things, safely (20 min)

Use a throwaway folder, so nothing here can hurt your real repository:

```bash
cd "$(mktemp -d)"
git init -b main
echo "first" > notes.txt && git add -A && git commit -m "First"
```

Try each, and run `git status` after every one:

| You want to | Command |
|---|---|
| Throw away edits to a file you have not added | `git restore notes.txt` |
| Take a file back out of the staging area | `git restore --staged notes.txt` |
| Fix the last commit's message (before pushing) | `git commit --amend -m "Better message"` |
| Undo a commit that is already pushed | `git revert HEAD` (adds a new commit that undoes it) |
| Put work aside for a minute | `git stash`, then `git stash pop` |
| See what changed | `git diff` (not added yet), `git diff --staged` (added) |

When you are done, delete the practice folder: `cd ~ && rm -rf <the folder mktemp printed>`.

- [ ] I tried every row, and I deleted the practice folder

## Stage 6. Start a brand-new project (dry run) (15 min)

Make a practice project the way you will for real ones:

```bash
mkdir ~/git-practice && cd ~/git-practice
git init -b main
```

Create `.gitignore` with:

```text
# secrets
.env
.env.*
*.pem
*.key
# dependencies and builds
node_modules/
.venv/
__pycache__/
dist/
build/
# local data
*.db
*.sqlite
.DS_Store
```

Add a `README.md`, then:

```bash
echo "API_KEY=pretend" > .env
git add -A
git status
```

`git status` must not list `.env`. That is your `.gitignore` working. Commit, and stop there: `git commit -m "First commit"`.

For a real project you would now run `gh repo create <name> --private --source . --push`, then switch off Actions with `gh api -X PUT repos/treez250/<name>/actions/permissions -F enabled=false`. For this practice one, just delete it:

```bash
cd ~ && rm -rf ~/git-practice
```

- [ ] I saw `.gitignore` keep `.env` out, and I deleted the practice project

Next: [review](review.md).
