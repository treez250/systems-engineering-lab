# Module 10 review (25 min)

## Cheat sheet

- Boring means familiar, few moving parts, understood failure modes.
- Every dependency needs a written reason. "Standard library" counts.
- A backup you have never restored is a hope.
- Use SQLite's online backup API for a consistent snapshot while writes continue.
- Write a manifest: sha256, size, row counts, schema version.
- Restore checks, in order: checksum, integrity_check, row counts. Stop at the first failure.
- Restore to a new path. Remove stale -wal files. Rename into place last.
- RPO = how much you may lose. RTO = how long until you serve again. Measure both in a drill.
- Keep copies off the machine, and monitor backup freshness.

## Flashcards

<details><summary>Why is copying a SQLite file while it is in use unsafe?</summary>

Recent changes may sit in the -wal file, and a plain copy can catch the files at different moments, giving a database that is inconsistent or will not open.

</details>

<details><summary>What does the online backup API guarantee?</summary>

A copy of the database as of one instant, taken while it keeps serving.

</details>

<details><summary>Why rename the backup into place at the end?</summary>

A crash mid-backup leaves a .partial file, never something that looks like a finished backup.

</details>

<details><summary>Why delete a stale -wal file before restoring over a database?</summary>

SQLite would replay the old database's log onto the restored file and corrupt it.

</details>

<details><summary>RPO versus RTO?</summary>

RPO: how much data you can afford to lose. RTO: how long you can afford to be down.

</details>

<details><summary>What is the most common way backups fail?</summary>

The job silently stopped, or the backups were never restored and turn out to be unusable.

</details>

<details><summary>What makes a stack "boring" in a good way?</summary>

You can explain every part, debug it under pressure, and recover it from a written procedure.

</details>

## Interview questions

**1. How do you know your backups work?**
Restore them, on a schedule, into a separate environment, and verify the result: checksums, integrity checks, row counts, and the application running against it. Time it, and write the steps down so someone else can do it.

**2. How do you choose technology for a small team?**
Prefer what the team knows and what has well-understood failure modes. Count operational cost, not just features. Add a dependency only with a written reason and an owner. Simple systems scale further than people expect.

**3. What is your recovery plan if the database server dies?**
State the RPO and RTO, where backups live (off-machine), the exact restore procedure, how often it is drilled, and how long the last drill took.

**4. When is SQLite the wrong choice?**
Many writers from several machines, high write concurrency, or a need for the database to run separately from the app. Then a client-server database such as Postgres fits better.

## Explain it without notes

Explain to a business owner, in plain words, what RPO and RTO CallHub has today, and what it would cost to halve each.

## Write a decision record

`docs/architecture/adr-1001-sqlite-and-backups.md`: why SQLite, when you would move to Postgres, the backup schedule, retention, off-site copy, and the drill cadence.

## Portfolio write-up

```markdown
## Backups that prove themselves

**Problem.** Nightly file copies had never been restored and could capture half-written state.
**Approach.** (online backup API, manifests, verified restore, stale-WAL handling, a timed drill)
**Evidence.** (drill output; refused damaged backup; operations document with RPO and RTO)
**Tradeoffs.** (backups on the same disk until shipped elsewhere; storage per retained copy)
**Next improvement.** (for example: ship backups off-site and alert on freshness)
```
