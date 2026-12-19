"""A durable job queue on SQLite, with the same rules as Azure Service Bus queues.

REFERENCE SOLUTION for module 17.

Rules (each has a test):
  1. enqueue() stores a message; receive() hands out the oldest visible one and hides it for
     `lock_seconds` (Service Bus calls this peek-lock; SQS calls it the visibility timeout).
  2. ack(id) deletes it: the job is done.
  3. If the worker crashes and never acks, the lock expires and receive() hands the message out again.
     That is at-least-once delivery: handlers must be idempotent.
  4. fail(id) makes it visible again at once, and counts a delivery. Every receive counts a delivery too.
  5. A message received max_deliveries times without an ack moves to the dead-letter table instead of
     being handed out again (Service Bus: MaxDeliveryCount, dead-letter subqueue).
  6. Two workers must never receive the same message while its lock is valid.
"""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL,
    visible_at REAL NOT NULL, deliveries INTEGER NOT NULL DEFAULT 0, enqueued_at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS messages_visible ON messages (visible_at, id);
CREATE TABLE IF NOT EXISTS dead_letters (id INTEGER PRIMARY KEY, body TEXT NOT NULL, deliveries INTEGER NOT NULL,
    dead_at REAL NOT NULL);
"""


@dataclass
class Message:
    id: int
    body: dict
    deliveries: int


class JobQueue:
    def __init__(self, path: str | Path, lock_seconds: float = 30.0, max_deliveries: int = 5,
                 clock: Callable[[], float] = time.time):
        self.path, self.lock_seconds, self.max_deliveries, self.clock = Path(path), lock_seconds, max_deliveries, clock
        conn = self._connect()
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=30, isolation_level=None, check_same_thread=False)
        conn.execute("PRAGMA busy_timeout = 30000")
        return conn

    def enqueue(self, body: dict) -> int:
        conn = self._connect()
        try:
            now = self.clock()
            return conn.execute("INSERT INTO messages (body, visible_at, enqueued_at) VALUES (?, ?, ?)",
                                (json.dumps(body), now, now)).lastrowid
        finally:
            conn.close()

    def counts(self) -> dict:
        conn = self._connect()
        try:
            return {"waiting": conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
                    "dead": conn.execute("SELECT COUNT(*) FROM dead_letters").fetchone()[0]}
        finally:
            conn.close()

    def receive(self) -> Message | None:
        conn = self._connect()
        try:
            while True:
                conn.execute("BEGIN IMMEDIATE")      # the write lock: no other worker can pick the same row
                now = self.clock()
                row = conn.execute("SELECT id, body, deliveries FROM messages WHERE visible_at <= ? ORDER BY id LIMIT 1",
                                   (now,)).fetchone()
                if row is None:
                    conn.execute("COMMIT")
                    return None
                message_id, body, deliveries = row
                if deliveries >= self.max_deliveries:  # it keeps failing: park it for a human
                    conn.execute("INSERT INTO dead_letters (id, body, deliveries, dead_at) VALUES (?, ?, ?, ?)",
                                 (message_id, body, deliveries, now))
                    conn.execute("DELETE FROM messages WHERE id = ?", (message_id,))
                    conn.execute("COMMIT")
                    continue
                conn.execute("UPDATE messages SET visible_at = ?, deliveries = deliveries + 1 WHERE id = ?",
                             (now + self.lock_seconds, message_id))
                conn.execute("COMMIT")
                return Message(message_id, json.loads(body), deliveries + 1)
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def ack(self, message_id: int) -> None:
        conn = self._connect()
        try:
            conn.execute("DELETE FROM messages WHERE id = ?", (message_id,))
        finally:
            conn.close()

    def fail(self, message_id: int) -> None:
        conn = self._connect()
        try:
            conn.execute("UPDATE messages SET visible_at = ? WHERE id = ?", (self.clock(), message_id))
        finally:
            conn.close()
