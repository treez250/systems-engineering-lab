# Fixes for common Git problems

Module 0 has no code solution. These are the fixes you will need sooner or later.

## "I made changes on main by mistake" (not committed yet)

```bash
git switch -c module-NN-name
```

Your uncommitted changes move with you to the new branch.

## "I committed on main by mistake" (not pushed yet)

```bash
git branch module-NN-name        # a branch that keeps the commit
git reset --hard origin/main     # put main back to match GitHub
git switch module-NN-name
```

`reset --hard` throws away uncommitted changes on main. Commit or stash them first.

## "Updates were rejected because the remote contains work that you do not have"

Someone (or you, on GitHub) changed the branch. Bring it down first:

```bash
git pull
git push
```

## "Merge conflict"

Git could not combine two changes to the same lines. Open each file it names, find the markers, keep what is right, delete the markers:

```text
<<<<<<< HEAD
your version
=======
their version
>>>>>>> main
```

Then:

```bash
git add <file>
git commit
```

## "I committed a secret"

1. Rotate the secret at the service now. Assume it is public.
2. Remove the file from Git and ignore it:

```bash
git rm --cached .env
echo ".env" >> .gitignore
git commit -m "Stop tracking .env"
```

3. The old commit still contains the secret. Step 1 is what makes it harmless.

## "I want to see what a past commit changed"

```bash
git log --oneline
git show <commit>
```

## "I want to throw this branch away"

```bash
git switch main
git branch -D module-NN-name
git push origin --delete module-NN-name   # only if you pushed it
```
