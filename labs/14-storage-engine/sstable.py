"""A sorted string table (SSTable): the file format at the heart of LSM-tree databases.

MODULE 14 CHALLENGE - you write write_sstable() and SSTable. Tests: ./lab check 14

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

from pathlib import Path

BLOCK_KEYS = 16


def write_sstable(path: str | Path, items: dict[bytes, bytes]) -> None:
    raise NotImplementedError("Module 14 challenge: implement write_sstable()")


class SSTable:
    def __init__(self, path: str | Path):
        raise NotImplementedError("Module 14 challenge: implement SSTable")

    def get(self, key: bytes) -> bytes | None:
        raise NotImplementedError

    def range(self, start: bytes, end: bytes) -> list[tuple[bytes, bytes]]:
        """All (key, value) with start <= key < end, in key order."""
        raise NotImplementedError
