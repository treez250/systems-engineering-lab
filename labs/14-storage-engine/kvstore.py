"""A log-structured key-value store, in the style of Bitcask.

MODULE 14 (inside a database) - you write LogKV. Tests: ./lab check 14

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
        raise NotImplementedError("Module 14: implement LogKV")

    def put(self, key: bytes, value: bytes, sync: bool = False) -> None:
        raise NotImplementedError

    def get(self, key: bytes) -> bytes | None:
        raise NotImplementedError

    def delete(self, key: bytes, sync: bool = False) -> None:
        raise NotImplementedError

    def keys(self) -> list[bytes]:
        raise NotImplementedError

    def compact(self) -> None:
        raise NotImplementedError

    def file_size(self) -> int:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError
