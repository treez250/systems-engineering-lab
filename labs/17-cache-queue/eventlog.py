"""A partitioned, replayable event log: the model behind Kafka and Azure Event Hubs.

MODULE 17 CHALLENGE - you write EventLog and ConsumerGroup. Tests: ./lab check 17

A queue deletes a message once it is handled. A log keeps every event; each reader tracks its own
position (offset). Many independent readers ("consumer groups") can read the same events, and any of
them can rewind and replay.

  EventLog(partitions)       append(key, value) -> (partition, offset)
                             partition = a stable hash of key, so one key's events stay in order
                             (use zlib.crc32(key.encode()) % partitions, not Python's hash())
                             read(partition, offset, limit) -> list of (offset, key, value)
  ConsumerGroup(log, name)   poll(partition, limit) -> events after this group's committed offset
                             commit(partition, offset) -> remember that everything up to offset is done
                             seek(partition, offset)   -> rewind (or skip) to replay from offset
"""

from __future__ import annotations


class EventLog:
    def __init__(self, partitions: int = 4):
        raise NotImplementedError("Module 17 challenge: implement EventLog")


class ConsumerGroup:
    def __init__(self, log: EventLog, name: str):
        raise NotImplementedError("Module 17 challenge: implement ConsumerGroup")
