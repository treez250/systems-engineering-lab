"""A sorted string table (SSTable): the file format at the heart of LSM-tree databases.

REFERENCE SOLUTION for the module 14 challenge.

An SSTable is written once, with keys in sorted order, using the same records as kvstore.encode().
Every BLOCK_KEYS-th record's key and offset go into a small "sparse index" kept in memory.
To find a key: binary-search the sparse index for the last indexed key <= the key you want,
seek there, and read forward at most BLOCK_KEYS records. Range scans are a seek plus a sequential read.

Format: the records, then the sparse index as JSON ([[key hex, offset], ...]), then 8 bytes:
the offset where the index starts (big-endian unsigned long long, ">Q").
SSTable.bytes_read counts bytes read from the file by get() and range(), so tests can check
that a lookup reads one block, not the whole file.
"""

from __future__ import annotations

import bisect
import json
import os
import struct
from pathlib import Path

from kvstore import HEADER, encode

BLOCK_KEYS = 16


def write_sstable(path: str | Path, items: dict[bytes, bytes]) -> None:
    index = []
    with open(path, "wb") as out:
        for i, key in enumerate(sorted(items)):
            if i % BLOCK_KEYS == 0:
                index.append([key.hex(), out.tell()])
            out.write(encode(key, items[key]))
        index_at = out.tell()
        out.write(json.dumps(index).encode())
        out.write(struct.pack(">Q", index_at))
        out.flush()
        os.fsync(out.fileno())


class SSTable:
    def __init__(self, path: str | Path):
        self.file = open(path, "rb")
        self.file.seek(-8, os.SEEK_END)
        self.index_at = struct.unpack(">Q", self.file.read(8))[0]
        self.file.seek(self.index_at)
        raw = self.file.read()[:-8]
        pairs = json.loads(raw)
        self.keys = [bytes.fromhex(k) for k, _ in pairs]
        self.offsets = [o for _, o in pairs]
        self.bytes_read = 0

    def _records_from(self, offset: int):
        self.file.seek(offset)
        while self.file.tell() < self.index_at:
            header = self.file.read(HEADER.size)
            _crc, klen, vlen = HEADER.unpack(header)
            body = self.file.read(klen + vlen)
            self.bytes_read += HEADER.size + klen + vlen
            yield body[:klen], body[klen:]

    def _block_for(self, key: bytes) -> int | None:
        i = bisect.bisect_right(self.keys, key) - 1
        return None if i < 0 else self.offsets[i]

    def get(self, key: bytes) -> bytes | None:
        offset = self._block_for(key)
        if offset is None:
            return None
        for n, (k, v) in enumerate(self._records_from(offset)):
            if k == key:
                return v
            if k > key or n >= BLOCK_KEYS:
                return None
        return None

    def range(self, start: bytes, end: bytes) -> list[tuple[bytes, bytes]]:
        offset = self._block_for(start)
        out = []
        for k, v in self._records_from(self.offsets[0] if offset is None else offset):
            if k >= end:
                break
            if k >= start:
                out.append((k, v))
        return out
