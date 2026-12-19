# Module 14 reference solution

Spoilers. See it with `./lab solution 14`.

## LogKV

```text
open      delete leftover .compact; open "a+b"; recover()
recover   walk records: stop at incomplete or bad CRC; truncate there; later records win; tombstones remove
put       seek end; offset = tell(); write encode(k, v); flush; fsync if sync; index[k] = (offset, size)
get       seek offset; read size; check CRC; return the value
delete    append encode(k, None); drop k from the index
compact   write live records to .compact; fsync; os.replace over the data file; reopen; recover()
```

The important lines are the CRC check during recovery (it tells a torn tail from data), and `os.replace` after `fsync` in compaction (readers see the old file or the new one, never half of either).

## Measured on the author's Mac

| | LogKV | SQLite B-tree |
|---|---|---|
| write, no fsync | 4.6 us | 12.3 us |
| write, fsync | 36.3 us (macOS fsync, see below) | |
| read by key, median | 6.6 us | 2.1 us |

Compaction took 22 ms and shrank the file from 3.84 MB to 2.29 MB. A torn 30-byte tail was cut off on reopen, with all 18,300 keys intact.

## The questions

1. LogKV's write is one append with no tree to update and no transaction. Its read does a seek, a read, a CRC and some slicing in Python; SQLite does its lookup in C with pages already cached.
2. Old versions of overwritten keys, and tombstones plus the values they delete. Without compaction the file grows forever and recovery gets slower, because it reads everything.
3. Rewriting in place can be interrupted halfway, destroying the only copy. A new file plus an atomic rename leaves either the complete old file or the complete new one.
4. No. Python's `os.fsync` on macOS does not force the drive's cache to permanent storage; `fcntl.fcntl(fd, fcntl.F_FULLFSYNC)` does, and SQLite's `PRAGMA fullfsync = ON` uses it. On Linux, `fsync` is the real barrier; also fsync the directory after creating or renaming files.

## Challenge

`write_sstable` sorts keys, records `[key.hex(), offset]` every 16 records, writes the JSON index and an 8-byte footer. `SSTable.get` uses `bisect_right` on the sparse keys, seeks to that block and reads at most 16 records. A lookup in a 1,000-key table read under 300 bytes.

An LSM tree: write to the log (for durability) and a sorted in-memory memtable; when the memtable is big, flush it as an SSTable and start a new log. Reads check the memtable, then SSTables newest first. Compaction merges SSTables. A Bloom filter per SSTable lets a read skip files that cannot contain the key.
