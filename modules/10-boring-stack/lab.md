# Module 10 lab: prove you can get the data back

**Time: about 4 and a half hours in all.** Study guide 35 min, lab 2 h 50 min, challenge 30 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 3 h 38 min. Rebuild modules 0 to 9 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-10-boring-stack
```

## Stage 1. Run the baseline (15 min)

Count what CallHub depends on:

```bash
./lab doctor
grep -rhoE "^(import|from) [a-z_]+" apps/callhub/callhub | sort | uniq -c | sort -rn | head -20
```

Every import is from Python's standard library or from CallHub itself. One test already guards that:

```bash
./lab check 10
```

`test_callhub_uses_only_the_standard_library` passes. The backup tests fail: `backup.py` and `restore.py` are stubs.

Try the naive backup, and see why it is not enough:

```bash
./lab reset && ./lab setup
cp var/callhub.db /tmp/naive-copy.db
ls var/
```

You copied `callhub.db`, but recent writes may still sit in `callhub.db-wal`. A plain copy can miss them, or catch the two files at different moments. Delete the copy: `rm /tmp/naive-copy.db`.

- [ ] I can say why `cp callhub.db` is not a safe backup while CallHub runs

## Stage 2. Write the operations document (40 min)

Before writing code, write down what you would need at 3 a.m. Open `docs/operations.md` (the template is there) and fill in:

- every component (process, database file, config file, logs, workers) and what it is for
- every dependency, with the reason it exists. "Standard library" is a fine reason.
- how to start CallHub from an empty machine, step by step
- where backups go, how often, how long they are kept, and how to restore

You will fill in the measured RPO and RTO in stage 4.

- [ ] `docs/operations.md` describes every component and how to bring CallHub up from nothing

## Stage 3. Implement backup and restore (1 h 15 min)

**`tools/backup.py`, `backup(db_path, dest_dir)`:**

1. Name the files after the UTC time, with milliseconds: `callhub-20260105T100000123Z.db` and `.manifest.json`.
2. Open the source read-only (`sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)`), open a target with a `.partial` name, and call `source.backup(target)`.
3. Run `PRAGMA journal_mode = DELETE` on the target, so the snapshot is one self-contained file.
4. Read the row counts and schema versions from the target. Close both.
5. Rename `.partial` to the final name, so a half-written backup never looks finished.
6. Write the manifest (`file`, `sha256`, `bytes`, `created_at`, `schema_versions`, `row_counts`), also via a temporary name.

**`prune(dest_dir, keep)`:** delete all but the `keep` newest backups, snapshot and manifest together.

**`tools/restore.py`, `restore(manifest_path, target, force=False)`:** check sha256, refuse an existing target unless `force`, copy to a staging name, run `integrity_check` and compare row counts, delete stale `-wal` and `-shm` files next to the target, then move the staging file into place. Raise `RestoreError` with a clear reason at the first failed check.

```bash
./lab check 10
```

- [ ] `BackupRestoreTest` passes, including the damaged-backup and stale-WAL tests

## Stage 4. Drill and measure (30 min)

```bash
python3 labs/10-boring-stack/drill.py
```

The drill writes 3,000 calls, keeps writing during the backup, restores into a fresh folder, verifies, and times both steps. With the reference solution on the author's laptop:

```text
| Calls captured in the backup | 3,000 |
| Calls written after the snapshot instant (not in it) | 10 |
| Backup size | 3,145,728 bytes |
| Backup time | 0.02 s |
| Restore and verify time | 0.01 s |
| Checks passed | sha256, integrity_check, row counts for 8 tables |
```

Then do it by hand, the way you would in a real emergency:

```bash
python3 tools/backup.py --keep 7
ls var/backups/
python3 tools/restore.py var/backups/<the newest>.manifest.json --to /tmp/restored/callhub.db
CALLHUB_DB_PATH=/tmp/restored/callhub.db CALLHUB_WORKERS=0 ./lab serve --port 8081
```

Check that `GET /v1/call-sessions` on port 8081 shows your calls. Then delete `/tmp/restored`.

Now damage a backup on purpose (flip a byte with any hex editor, or `printf 'x' | dd of=<snapshot> bs=1 seek=5000 conv=notrunc`) and restore it. The restore must refuse, naming the checksum.

Fill in `docs/operations.md`: RPO (how often you back up, plus how long a backup takes) and RTO (measured restore time, plus the human steps around it).

Answer in `results/10-boring-stack.md`:

1. Why does the snapshot not include the 10 calls written during the backup? Is that a bug?
2. What is your real RTO, including the time a person needs to find the runbook and run it?
3. What would you change before trusting this with real customer data?

**What this does not prove:**

- That backups survive losing this disk. They live in `var/backups/` on the same disk. Copy them off-machine.
- Restore time for a large database. 3 MB in 0.01 s says nothing about 300 GB.
- That someone other than you can follow the procedure. Ask someone to try it from `docs/operations.md` alone.

- [ ] `results/10-restore-drill.md` exists and `docs/operations.md` has measured RPO and RTO

## Stage 5. Save it to Git (10 min)

```bash
./lab check 10
git status
git add -A
git status
git commit -m "Module 10: verified backups and restore drill"
git push -u origin module-10-boring-stack
gh pr create --fill --base main
```

The second `git status` should list your work (tools/backup.py, tools/restore.py, docs/operations.md, results/) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: know when backups stop (30 min)

A backup job that silently stopped three weeks ago is the most common way to lose data.

Implement `newest_backup_age_hours(dest_dir, now=None)`: the age of the newest manifest's `created_at`, in hours, or `None` if there is none. Then write a small script that exits non-zero when the newest backup is older than your RPO, suitable for a cron job or a monitor. Explain where its alert should go, and what should happen if the monitor itself stops running.

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 10
git add -A
git status
git commit -m "Module 10 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
