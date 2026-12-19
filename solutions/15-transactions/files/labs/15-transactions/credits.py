"""Spending a tenant's prepaid credits, from many requests at once.

REFERENCE SOLUTION for module 15. Explanation: modules/15-transactions/solution.md

spend_naive() is how most bugs of this kind start: read the balance, decide in Python, write the new
balance. Between the read and the write, another request can do the same thing.
"""

from __future__ import annotations

import random
import sqlite3
import time
from pathlib import Path

SCHEMA = "CREATE TABLE IF NOT EXISTS wallets (tenant TEXT PRIMARY KEY, balance INTEGER NOT NULL, version INTEGER NOT NULL DEFAULT 0)"
WORK_SECONDS = 0.001   # the request does a little work between reading and writing (pricing, logging)


def connect(path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=30, isolation_level=None, check_same_thread=False)
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


def setup(path: str | Path, tenant: str, balance: int) -> None:
    conn = connect(path)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute(SCHEMA)
    conn.execute("INSERT OR REPLACE INTO wallets (tenant, balance, version) VALUES (?, ?, 0)", (tenant, balance))
    conn.close()


def balance(conn: sqlite3.Connection, tenant: str) -> int:
    return conn.execute("SELECT balance FROM wallets WHERE tenant = ?", (tenant,)).fetchone()[0]


def spend_naive(conn: sqlite3.Connection, tenant: str, amount: int) -> bool:
    """Read, decide, write. Provided, and wrong under concurrency."""
    current = balance(conn, tenant)
    if current < amount:
        return False
    time.sleep(WORK_SECONDS)
    conn.execute("UPDATE wallets SET balance = ? WHERE tenant = ?", (current - amount, tenant))
    return True


def spend_atomic(conn: sqlite3.Connection, tenant: str, amount: int) -> bool:
    """Let the database check and change the balance in ONE statement. True if the credits were spent.

    Hint: UPDATE ... SET balance = balance - ? WHERE tenant = ? AND balance >= ?, then look at rowcount.
    """
    cursor = conn.execute(
        "UPDATE wallets SET balance = balance - ?, version = version + 1 WHERE tenant = ? AND balance >= ?",
        (amount, tenant, amount))
    return cursor.rowcount == 1


def spend_optimistic(conn: sqlite3.Connection, tenant: str, amount: int, attempts: int = 50) -> bool:
    """Read balance and version, do the work (sleep WORK_SECONDS), then write only if the version is unchanged:
    UPDATE ... SET balance = ?, version = version + 1 WHERE tenant = ? AND version = ?.
    If no row changed, someone else won: wait a random 0 to 2 ms (jitter, module 6), read again and retry,
    up to `attempts` times.
    Return False if the balance is too low. Raise RuntimeError if every attempt lost the race."""
    for _ in range(attempts):
        current, version = conn.execute("SELECT balance, version FROM wallets WHERE tenant = ?", (tenant,)).fetchone()
        if current < amount:
            return False
        time.sleep(WORK_SECONDS)
        cursor = conn.execute("UPDATE wallets SET balance = ?, version = version + 1 WHERE tenant = ? AND version = ?",
                              (current - amount, tenant, version))
        if cursor.rowcount == 1:
            return True                      # nobody changed it since we read it
        time.sleep(random.random() * 0.002)  # someone else won: back off a little, with jitter
    raise RuntimeError(f"gave up after {attempts} conflicting attempts")
