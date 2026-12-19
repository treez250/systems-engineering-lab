# Module 14. Inside a database: logs, indexes, B-trees and LSM trees

Inspired by Martin Kleppmann's "Designing Data-Intensive Applications" (chapter 3) and the Bitcask paper from Basho.
Time: about 5 and a half hours in all (study guide 50 min, lab 3 h 15 min, challenge 1 h, review 25 min). You build: a key-value store on disk that survives crashes, with compaction, measured against SQLite's B-tree. Challenge: an SSTable, the file format inside LSM-tree databases.

![Three ways to store and find data](diagram.svg)

## The problem, as a story

Every database in module 13 promises the same thing: what you write stays written, and you can find it again fast. The power can fail halfway through a write. The disk is a thousand times slower than memory. How do they keep the promise?

The fastest way to learn is to build one. In this module you write about 100 lines of Python that store data the way Riak's Bitcask engine does, and you crash it on purpose.

## The simplest database that works

Append every write to the end of a file. Keep a dictionary in memory from each key to where its latest record starts. That is it:

- **Writes** never seek or overwrite: they append. Disks and SSDs love that.
- **Reads** are one dictionary lookup, then one read from the file.
- **Updates and deletes** append a new record (a delete is a "tombstone"). The old record becomes garbage.
- **Compaction** rewrites only the live records into a new file, then swaps it in atomically.
- **Restart** reads the file from the start and rebuilds the dictionary.

The catch: every key must fit in memory, and range queries ("all keys from A to C") need a scan.

## Three families of storage engines

| Engine | How it works | Good at | Weak at | Used by |
|---|---|---|---|---|
| Hash index over a log | Append-only file, in-memory hash of key to offset | Very fast writes and point reads | Keys must fit in RAM; no ranges | Bitcask (Riak) |
| B-tree | Fixed-size pages in a sorted tree, updated in place, with a write-ahead log | Reads, ranges, predictable latency | Random writes cost more; pages fragment | PostgreSQL, MySQL InnoDB, SQLite, SQL Server |
| LSM tree | Writes go to a sorted in-memory table, flushed to sorted files (SSTables), merged in the background | Very high write rates, compression | Reads may check several files; compaction uses disk bandwidth | RocksDB, Cassandra, ScyllaDB, LevelDB |

## Vocabulary

| Term | Plain meaning |
|---|---|
| Write-ahead log (WAL) | Write the change to a log, safely, before changing the main data. After a crash, replay the log |
| fsync | Ask the operating system to put the bytes on the disk, not just in memory. Slow and essential |
| Torn write | A crash in the middle of a write, leaving half a record |
| CRC (checksum) | A short number computed from the bytes. If it no longer matches, the bytes are damaged |
| Compaction | Rewriting data files to drop overwritten and deleted records |
| SSTable | Sorted string table: an immutable file of records in key order, with a small index |
| Memtable | The in-memory sorted buffer an LSM tree writes to first |
| Bloom filter | A small structure that says "definitely not here" or "maybe here", so reads skip files |
| Write / read / space amplification | How many times more bytes the engine writes, reads or stores than you asked for |

## Durability is a chain

Your data is only as safe as the weakest step: your program's buffer, the operating system's cache, the disk's own cache, the disk. `flush()` moves bytes from your program to the operating system. `fsync()` asks for them to reach the disk.

On macOS, `fsync` stops at the drive's cache; only the `F_FULLFSYNC` option forces bytes to permanent storage (SQLite has `PRAGMA fullfsync` for this). That is why the "safe" write in this lab looks cheap on a Mac. On Linux servers, `fsync` is the real thing, and it costs far more than an unsynced write (module 3 measured SQLite's FULL against NORMAL).

## Why you should care when you only use managed databases

You will choose between them. Write-heavy, append-mostly data (events, messages, metrics) suits LSM engines such as Cassandra (Azure Managed Instance for Apache Cassandra). Read-heavy data with ranges and transactions suits B-trees (Azure Database for PostgreSQL, Azure SQL). Cloud tiers are priced by storage throughput (IOPS), and compaction, vacuum and checkpoints all spend it.

## When to use it, and what it costs

- You will rarely write a storage engine. You will often tune one: fsync settings, compaction, vacuum, page and cache sizes.
- Costs of durability: fsync on every commit limits commits per second; batching commits ("group commit") trades a little latency for much more throughput.
- Failure modes: trusting a write that was only flushed; disks that lie about fsync; compaction falling behind until reads slow down or the disk fills.

## On a voice platform

Call event streams and media quality samples are write-heavy and append-only: LSM territory. Billing and call records want B-tree transactions. And every recording upload is a torn-write problem: write to a temporary name, verify, then rename into place (module 10 did exactly that for backups).

## Read

- Designing Data-Intensive Applications, Martin Kleppmann, chapter 3
- [Bitcask: A Log-Structured Hash Table for Fast Key/Value Data](https://riak.com/assets/bitcask-intro.pdf), Justin Sheehy and David Smith (the paper this lab follows)
- The SQLite documentation pages "Atomic Commit In SQLite" and "Write-Ahead Logging", at sqlite.org

## Files you will touch

- `labs/14-storage-engine/kvstore.py`: `LogKV`, the whole guided lab
- `labs/14-storage-engine/sstable.py`: the challenge

Next: [the lab](lab.md).
