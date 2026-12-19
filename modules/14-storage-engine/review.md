# Module 14 review (25 min)

## Cheat sheet

- Append-only log + in-memory hash index = fast writes and point reads (Bitcask).
- B-trees: sorted pages updated in place, protected by a write-ahead log. Good reads and ranges.
- LSM trees: memtable, then sorted immutable SSTables merged by compaction. Great write throughput.
- Every record carries a CRC; recovery keeps the good prefix and cuts a torn tail.
- flush puts bytes in the operating system; fsync asks for the disk. On macOS, only F_FULLFSYNC reaches permanent storage.
- Replace files atomically: write a temporary file, fsync, rename.
- Compaction reclaims space from overwrites and deletes, and costs disk bandwidth.
- Managed databases hide this, but you still pay for it in IOPS, latency and tuning.

## Flashcards

<details><summary>Why are append-only writes fast?</summary>

No seeks and no overwriting: the disk writes sequentially, and old data is never touched.

</details>

<details><summary>What is a tombstone?</summary>

A record that says "this key is deleted". The old value stays in the file until compaction removes both.

</details>

<details><summary>How does recovery handle a crash in the middle of a write?</summary>

It reads records in order and stops at the first one that is incomplete or fails its checksum, then truncates the file there.

</details>

<details><summary>B-tree or LSM tree for a write-heavy event stream?</summary>

LSM tree: it turns random writes into sequential ones and compresses well. B-trees suit read-heavy, range-heavy, transactional data.

</details>

<details><summary>What does an SSTable's sparse index buy you?</summary>

You keep only every Nth key in memory, yet find any key by reading one small block.

</details>

<details><summary>What does a Bloom filter do in an LSM tree?</summary>

It tells a read which SSTables definitely do not contain a key, so most lookups skip most files.

</details>

<details><summary>What is write amplification?</summary>

The engine writing more bytes than you asked for: the WAL, compaction rewrites, page rewrites.

</details>

## Interview questions

**1. How does a database make a write durable?**
It writes the change to a log and fsyncs it before acknowledging the commit, then updates the main data structures later. After a crash it replays the log. Group commit batches several transactions into one fsync to raise throughput.

**2. Compare B-trees and LSM trees.**
B-trees update fixed-size pages in place: predictable reads and good range scans, more random writes. LSM trees buffer writes in memory and flush sorted files: high write throughput and compression, but reads may touch several files and compaction competes for disk bandwidth.

**3. How would you replace a file safely?**
Write the new content to a temporary file in the same directory, fsync it, rename it over the old one (atomic on POSIX), and fsync the directory.

**4. Why do databases checksum pages or records?**
Disks, controllers and memory can corrupt bytes silently. A checksum turns silent corruption into a detected error.

## Explain it without notes

Draw LogKV's file after these writes: put a=1, put b=2, put a=3, delete b. Mark the live records, the garbage, and what compaction leaves.

## Write a decision record

`docs/architecture/adr-1401-event-storage.md`: CallHub stores per-second call quality samples for every call. B-tree (PostgreSQL) or LSM (Cassandra), and on which Azure service? Include write rate, retention and how reads happen.

## Portfolio write-up

```markdown
## A crash-safe key-value store in 100 lines

**Problem.** Understand how a database keeps writes safe and findable.
**Approach.** (append-only log with CRCs, in-memory index, torn-write recovery, atomic compaction; SSTables for ranges)
**Evidence.** (bench output against SQLite; the crash test; compaction from 3.84 MB to 2.29 MB)
**Tradeoffs.** (keys in memory; no locking; macOS fsync caveat)
**Next improvement.** (for example: a memtable plus SSTables, an LSM tree)
```
