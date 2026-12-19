"""A log-structured key-value store, in the style of Bitcask.

REFERENCE SOLUTION for module 14. Explanation: modules/14-storage-engine/solution.md

On disk, one append-only file of records:

    +-----------+------------+--------------+---------+-----------+
    | crc32 (4) | key len (4)| value len (4)| key ... | value ... |
    +-----------+------------+--------------+---------+-----------+

  * Big-endian unsigned ints: struct format ">III". HEADER = 12 bytes.
  * crc32 covers everything after itself: the two lengths, the key and the value (zlib.crc32).
  * A delete is a "tombstone": value length TOMBSTONE (0xFFFFFFFF) and no value bytes.

In memory, a dict from key to (offset of the record, total record size). That is the whole index:
a read is one seek and one read. Writes never change old bytes; they only append.

Rules (each has a test):
  1. put/get/delete behave like a dict; keys and values are bytes.
  2. Reopening the file rebuilds the index by reading every record in order: later records win.
  3. A crash can leave a half-written record at the end. On open, stop at the first record that is
     incomplete or fails its CRC, and truncate the file there. Earlier records are kept.
  4. put(..., sync=True) calls os.fsync so the record survives power loss; sync=False only flushes.
  5. compact() writes only the live records to "<path>.compact", fsyncs it, then os.replace()s it over
     the data file, and rebuilds the index. A leftover "<path>.compact" from a crash is deleted on open.
"""

from __future__ import annotations

import os
import struct
import zlib
from pathlib import Path

HEADER = struct.Struct(">III")
TOMBSTONE = 0xFFFFFFFF


def encode(key: bytes, value: bytes | None) -> bytes:
    """One record. value None means a tombstone. Provided."""
    vlen = TOMBSTONE if value is None else len(value)
    body = struct.pack(">II", len(key), vlen) + key + (value or b"")
    return struct.pack(">I", zlib.crc32(body)) + body


class LogKV:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        Path(str(self.path) + ".compact").unlink(missing_ok=True)   # a compaction that crashed halfway
        self.index: dict[bytes, tuple[int, int]] = {}
        self.dead_bytes = 0
        self.file = open(self.path, "a+b")
        self._recover()

    def _recover(self) -> None:
        """Read every record; keep the good prefix; cut off a torn or corrupt tail."""
        self.file.seek(0)
        data = self.file.read()
        offset = 0
        self.index.clear()
        self.dead_bytes = 0
        while offset + HEADER.size <= len(data):
            crc, klen, vlen = HEADER.unpack_from(data, offset)
            size = HEADER.size + klen + (0 if vlen == TOMBSTONE else vlen)
            if offset + size > len(data) or zlib.crc32(data[offset + 4:offset + size]) != crc:
                break
            key = data[offset + HEADER.size:offset + HEADER.size + klen]
            old = self.index.pop(key, None)
            if old:
                self.dead_bytes += old[1]
            if vlen == TOMBSTONE:
                self.dead_bytes += size
            else:
                self.index[key] = (offset, size)
            offset += size
        if offset < len(data):
            self.file.truncate(offset)          # everything after the last good record is a torn write
            self.file.flush()
            os.fsync(self.file.fileno())

    def _append(self, record: bytes, sync: bool) -> int:
        self.file.seek(0, os.SEEK_END)
        offset = self.file.tell()
        self.file.write(record)
        self.file.flush()
        if sync:
            os.fsync(self.file.fileno())
        return offset

    def put(self, key: bytes, value: bytes, sync: bool = False) -> None:
        record = encode(key, value)
        offset = self._append(record, sync)
        old = self.index.get(key)
        if old:
            self.dead_bytes += old[1]
        self.index[key] = (offset, len(record))

    def get(self, key: bytes) -> bytes | None:
        entry = self.index.get(key)
        if entry is None:
            return None
        offset, size = entry
        self.file.seek(offset)
        data = self.file.read(size)
        crc, klen, vlen = HEADER.unpack_from(data)
        if zlib.crc32(data[4:]) != crc:
            raise IOError(f"corrupt record at offset {offset}")
        return data[HEADER.size + klen:]

    def delete(self, key: bytes, sync: bool = False) -> None:
        if key not in self.index:
            return
        record = encode(key, None)
        self._append(record, sync)
        self.dead_bytes += self.index.pop(key)[1] + len(record)

    def keys(self) -> list[bytes]:
        return sorted(self.index)

    def compact(self) -> None:
        tmp = Path(str(self.path) + ".compact")
        with open(tmp, "wb") as out:
            for key in self.keys():
                out.write(encode(key, self.get(key)))
            out.flush()
            os.fsync(out.fileno())
        self.file.close()
        os.replace(tmp, self.path)              # atomic: readers see the old file or the new one, never half
        self.file = open(self.path, "a+b")
        self._recover()

    def file_size(self) -> int:
        self.file.seek(0, os.SEEK_END)
        return self.file.tell()

    def close(self) -> None:
        self.file.close()
