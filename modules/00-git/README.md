# Module 0. Git: save every project, one module at a time

Do this module first. Every other module ends by saving your work with the steps you learn here.
Time: about 2 hours in all (study guide 20 min, lab 1 h 35 min, review 15 min). You build: your first branch, commit and pull request on this repository, and the habit of one branch per module. You also learn the steps to put any new project on GitHub.

## The idea, in one picture

Git keeps snapshots of a folder. Each snapshot is a **commit**: the files as they were, a message saying why, your name and the time. GitHub keeps a copy of those snapshots online.

Your work moves through four places:

| Place | What it is | Command that moves work forward |
|---|---|---|
| Working folder | The files you edit, on your Mac | (you edit) |
| Staging area | What will go into the next commit | `git add` |
| Local repository | Your commits, on your Mac | `git commit` |
| GitHub | The online copy, which others (and your portfolio) see | `git push` |

Nothing reaches GitHub until you `push`. Nothing is saved in Git until you `commit`.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Repository (repo) | A folder Git is tracking, with all its history |
| Commit | One saved snapshot, with a message |
| Branch | A named line of work. `main` is the finished line; you do each module on its own branch |
| Remote, `origin` | The copy on GitHub |
| Push / pull | Send your commits to GitHub / bring GitHub's commits down |
| Pull request (PR) | A request to merge a branch into `main`, with a page that shows the change |
| Merge | Bring a branch's commits into `main` |
| `.gitignore` | A list of files Git must never track, such as `var/`, databases and secrets |

## The loop you will use for every module

```text
start:   git switch main  ->  git pull  ->  git switch -c module-NN-name
work:    edit, ./lab check NN, edit again
save:    git status  ->  git add -A  ->  git status  ->  git commit -m "..."  ->  git push
finish:  gh pr create  ->  read it on GitHub  ->  gh pr merge  ->  back to main
```

Why a branch per module: `main` always holds finished, working modules. Each pull request tells one story (problem, change, evidence), which is exactly what a reviewer or interviewer wants to click through.

## What never goes into Git

- **Secrets:** API keys, passwords, `.env` files, private keys. Once pushed, assume a secret is public: change it at the service first, then remove it from the repo.
- **Generated or local state:** this repo's `var/` (databases, logs, backups). The `.gitignore` already blocks it.
- **Huge files:** videos, database dumps, `node_modules`. Git keeps every version forever.

`git status` before every commit is how you catch these.

## GitHub Actions stays off

Actions runs automated jobs on GitHub and uses up included minutes. It is switched off for this repository. For a new repository, switch it off right after creating it (the command is in the lab). Turn it on only on purpose, with a minute budget.

## Starting any new project

The same steps work for every project you start:

```bash
mkdir ~/my-project && cd ~/my-project
git init -b main
```

Create a `.gitignore` before the first commit (the lab has a starter one), then:

```bash
git add -A
git status
git commit -m "First commit"
gh repo create my-project --private --source . --push
gh api -X PUT repos/treez250/my-project/actions/permissions -F enabled=false
```

For a folder that already has code, skip `mkdir` and start at `git init -b main`. Read `git status` carefully before the first commit: that is when secrets and junk sneak in.

## Read

- [Pro Git](https://git-scm.com/book/en/v2), chapters 1 to 3 (free online)
- [GitHub CLI manual](https://cli.github.com/manual/): `gh repo create`, `gh pr create`, `gh pr merge`

Next: [the lab](lab.md).
