# Module 10 reference solution

Spoilers. See it with `./lab solution 10`.

## backup()

```python
source = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=30)
target = sqlite3.connect(partial)
source.backup(target)                       # every page from the same instant
target.execute("PRAGMA journal_mode = DELETE")
counts, versions = row_counts(target), [...]
partial.replace(snapshot)                   # never looks finished until it is
write manifest to .partial, then replace
```

`prune()` sorts manifests by name (the timestamp sorts by age) and deletes the older ones with their snapshots.

## restore()

Checksum, refuse to overwrite, copy to `<target>.restoring`, `integrity_check`, compare row counts, delete stale `-wal`/`-shm`, rename into place. Any failure deletes the staging file and raises `RestoreError` with the reason.

## Measured on the author's laptop

Drill: 3,000 calls captured, 10 written after the snapshot instant, 3,145,728 bytes, backup 0.02 s, restore and verify 0.01 s, 8 tables checked.

## The questions

1. Not a bug. The snapshot is one instant. Calls written after it belong in the next backup. That gap is exactly what RPO measures.
2. Machine time was 0.01 s. Real RTO is dominated by people: noticing, finding the procedure, getting access, deciding to restore. Write all of that into the runbook and time a full drill.
3. Ship backups off the machine, encrypt them, monitor freshness, drill monthly, and test a restore of realistic size.

## Challenge

```python
manifests = sorted(dest_dir.glob("callhub-*.manifest.json"))
created = json.loads(manifests[-1].read_text())["created_at"]
return (now - parse(created)) / 3600
```

The alert should go where someone acts within your RPO. Monitor the monitor with a dead man's switch: a service that alerts when it stops hearing a regular "still alive" ping.
