# Module 10. A boring stack you can run, explain and restore

Inspired by Zerodha's public writing on keeping a lean, simple technology stack.
Time: about 4 and a half hours in all (study guide 35 min, lab 2 h 50 min, challenge 30 min, review 25 min). You build: consistent online backups, a restore that proves itself, a timed restore drill, and an operations document that justifies every dependency. Challenge: backup freshness monitoring.

![Backups you have proven](diagram.svg)

## The problem, as a story

CallHub has run for a year. Someone asks three questions:

1. If this laptop dies right now, how much data do we lose?
2. How long until we are serving again?
3. Has anyone ever actually restored a backup?

The honest answers are "all of it", "nobody knows", and "no". There is a nightly `cp callhub.db`. It has never been opened. Copying a SQLite file while it is being written can capture a half-written state, so it may not even open.

## What "boring" means here

Not old, and not bad. Boring means:

- **Familiar:** you can debug it at 3 a.m. without a search engine.
- **Few moving parts:** every component is something that can break, page you, or need an upgrade.
- **Understood failure modes:** you know how it breaks and how to recover.

Zerodha's engineering team has written about choosing the right tool for the job, keeping code and stack simple, and favoring common sense over novelty, while avoiding both microservice sprawl and monolith bloat. CallHub follows the same idea: Python's standard library, one process, one SQLite file, config in a JSON file. No package to install.

The test of a boring stack: you can bring it up from nothing, explain every component, and restore its data, all from a written procedure.

## Vocabulary

| Term | Plain meaning |
|---|---|
| RPO, recovery point objective | How much data you may lose: the gap since the last good backup |
| RTO, recovery time objective | How long until you are serving again |
| Online backup | A copy taken while the database keeps serving |
| Consistent snapshot | A copy of one single instant, not a mix of before and after |
| Manifest | A small file describing a backup: checksum, size, row counts, schema version |
| Restore drill | Actually restoring, on a schedule, and timing it |
| Dependency budget | A deliberate limit on outside packages, each with a written reason |

## Backups that are worth having

- **Consistent:** SQLite's online backup API copies the database as of one instant, even while CallHub writes.
- **Described:** a manifest with sha256, size and row counts, so a restore can prove it got everything.
- **Verified on restore:** checksum, then `PRAGMA integrity_check`, then row counts. Stop at the first failure and say which.
- **Never destructive by accident:** restore to a new path; replace a live database only on purpose. Remove any stale `-wal` file, or SQLite will replay old changes onto the restored copy.
- **Off this disk:** a backup next to the database dies with the disk. Copy it somewhere else.
- **Drilled:** a restore you have never run is a hope, not a plan.

## When to use it, and what it costs

- Always, for any data you cannot recreate.
- Costs: storage, a scheduled job, and an hour each month for a drill.
- Failure modes: backups that cannot be restored; backups on the same disk; nobody watching whether the nightly job still runs (the challenge).

## On a voice platform

Call records and recordings metadata are evidence for billing disputes and compliance. Losing a day of them is a business problem, not just an engineering one. Know your RPO and RTO, and prove them.

## Read

- [Hello, World!](https://zerodha.tech/blog/hello-world/), Zerodha tech blog
- [Being future ready with common sense](https://zerodha.tech/blog/being-future-ready-with-common-sense/), Zerodha tech blog
- The SQLite documentation pages on the online backup API and on `PRAGMA integrity_check`, at sqlite.org

## Files you will touch

- `tools/backup.py`: `backup()` and `prune()`
- `tools/restore.py`: `restore()`
- `docs/operations.md`: every component, why it exists, how to recover it
- Challenge: `newest_backup_age_hours()` in `tools/backup.py`

Next: [the lab](lab.md).
