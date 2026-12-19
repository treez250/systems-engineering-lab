"""A partitioned, replayable event log: the model behind Kafka and Azure Event Hubs.

REFERENCE SOLUTION for the module 17 challenge.
"""

from __future__ import annotations

import threading
import zlib


class EventLog:
    def __init__(self, partitions: int = 4):
        self.partitions = [[] for _ in range(partitions)]
        self.lock = threading.Lock()

    def partition_for(self, key: str) -> int:
        return zlib.crc32(key.encode()) % len(self.partitions)

    def append(self, key: str, value) -> tuple[int, int]:
        p = self.partition_for(key)
        with self.lock:
            self.partitions[p].append((key, value))
            return p, len(self.partitions[p]) - 1

    def read(self, partition: int, offset: int, limit: int = 100) -> list[tuple[int, str, object]]:
        events = self.partitions[partition][offset:offset + limit]
        return [(offset + i, k, v) for i, (k, v) in enumerate(events)]


class ConsumerGroup:
    def __init__(self, log: EventLog, name: str):
        self.log, self.name = log, name
        self.committed = [-1] * len(log.partitions)    # last offset fully handled, per partition

    def poll(self, partition: int, limit: int = 100) -> list[tuple[int, str, object]]:
        return self.log.read(partition, self.committed[partition] + 1, limit)

    def commit(self, partition: int, offset: int) -> None:
        self.committed[partition] = offset

    def seek(self, partition: int, offset: int) -> None:
        self.committed[partition] = offset - 1
