# Module 14 lab: build a database that survives a crash

**Time: about 5 and a half hours in all.** Study guide 50 min, lab 3 h 15 min, challenge 1 h, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 5 h 13 min. Rebuild modules 0 to 13 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-14-storage-engine
```

## Stage 1. Run the baseline (15 min)

Read `labs/14-storage-engine/kvstore.py` from the top. The record format, the five rules and a provided `encode()` are there.

```bash
python3 -c "import sys; sys.path.insert(0, 'labs/14-storage-engine'); import kvstore; print(kvstore.encode(b'call:1', b'ringing').hex(' '))"
```

Label each part of the bytes it prints: the CRC, the two lengths, the key, the value.

```bash
./lab check 14
```

- [ ] I can point at each part of one encoded record

## Stage 2. See why each rule exists (20 min)

Before coding, write one sentence per rule in the docstring: what goes wrong without it? For example, rule 3: if you crash halfway through writing a record and never check, the next open reads garbage lengths and either crashes or invents data.

Then look at how a real database does it:

```bash
python3 -c "import sqlite3; c = sqlite3.connect(':memory:'); print(c.execute('PRAGMA journal_mode').fetchone(), c.execute('PRAGMA synchronous').fetchone())"
```

- [ ] One sentence per rule, written down

## Stage 3. Build LogKV (2 h)

In `labs/14-storage-engine/kvstore.py`, in this order. Run `./lab check 14` after each:

1. **Open:** open the file in `"a+b"` mode; keep a dict `index: key -> (offset, size)`.
2. **put:** seek to the end, note the offset, write `encode(key, value)`, flush, and `os.fsync` only if `sync`. Update the index.
3. **get:** look up the offset, seek, read `size` bytes, check the CRC, return the value.
4. **delete:** append a tombstone (`encode(key, None)`), remove the key from the index.
5. **Recovery on open:** read the whole file; walk records with `HEADER.unpack_from`; stop at the first record that runs past the end or fails `zlib.crc32`; `truncate` there. Later records for the same key replace earlier ones.
6. **compact:** write every live record to `<path>.compact`, fsync it, `os.replace` it over the data file, reopen, rebuild. Delete any leftover `.compact` file when opening.

Stuck for more than 30 minutes? `./lab solution 14` shows the reference as a diff.

- [ ] `LogKVTest` passes

## Stage 4. Measure, and crash it on purpose (30 min)

```bash
python3 labs/14-storage-engine/bench.py
```

With the reference solution, on the author's Mac:

```text
operation                                      LogKV   SQLite B-tree
write, no fsync (us)                             4.6            12.3
write, fsync every record (us)                  36.3               -
read by key, median (us)                         6.6             2.1

file after 20,000 writes: 2.54 MB; after overwriting half and deleting 2,000: 3.84 MB; after compaction: 2.29 MB (22 ms)
crash test: appended a torn record; reopened: 18,300 keys, last value intact: True, file cut from 2,285,920 to 2,285,890 bytes
```

Answer in `results/14-storage-engine.md`:

1. Why are your writes faster than SQLite's, and your reads slower? (Think about what each does per operation, and Python versus C.)
2. The file grew from 2.54 MB to 3.84 MB without any new keys. Where did the space go, and what would happen if compaction never ran?
3. Why does compaction write to a new file and rename it, instead of rewriting the data file in place?
4. On your Mac, is a write with `sync=True` truly on the disk? What would you do differently on a Linux server, and in SQLite?

**What this does not prove:**

- Durability against power loss: the test truncates and corrupts files, but never pulls the plug.
- Behaviour with many writers: LogKV has no locks.
- Memory limits: every key lives in RAM. That is Bitcask's real constraint.

- [ ] Results file written

## Stage 5. Save it to Git (10 min)

```bash
./lab check 14
git status
git add -A
git status
git commit -m "Module 14: crash-safe key-value store"
git push -u origin module-14-storage-engine
gh pr create --fill --base main
```

The second `git status` should list your work (labs/14-storage-engine/kvstore.py, results/14-storage-engine.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: an SSTable (1 h)

LSM-tree databases flush sorted data into immutable SSTables and find keys with a small sparse index. Implement `write_sstable` and `SSTable` in `labs/14-storage-engine/sstable.py`, following its docstring:

- records in sorted key order, the sparse index (every 16th key) as JSON, then the index's offset in the last 8 bytes
- `get`: binary search the sparse index (`bisect`), then read at most one block
- `range(start, end)`: seek to the right block, read forward until `end`

The test checks that a lookup reads about one block, not the file. Then explain: how would you combine LogKV (as a memtable and log) with SSTables to get an LSM tree, and what would a Bloom filter save?

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 14
git add -A
git status
git commit -m "Module 14 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
