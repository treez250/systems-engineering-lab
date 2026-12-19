"""SQLite access. One connection per unit of work, WAL mode, explicit transactions.

Why SQLite: it ships with Python, needs no server, and is fast for one machine.
Module 10 asks you to defend that choice. Module 04 uses Postgres instead.
"""

from __future__ import annotations

import contextlib
import queue
import sqlite3
from pathlib import Path
from typing import Iterator

from . import clock

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


class Database:
    """REFERENCE SOLUTION for module 03: keep idle connections and reuse them.

    Opening a SQLite connection and setting its pragmas cost about 400 us on the
    workshop laptop. A query on an open connection cost under 1 us. So the pool
    keeps up to `max_idle` open connections and hands them out again.
    """

    def __init__(self, path: Path | str, max_idle: int = 8):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connections_opened = 0
        self._idle: queue.LifoQueue[sqlite3.Connection] = queue.LifoQueue(maxsize=max_idle)

    def _acquire(self) -> sqlite3.Connection:
        try:
            return self._idle.get_nowait()
        except queue.Empty:
            return self.connect()

    def _release(self, conn: sqlite3.Connection) -> None:
        if conn.in_transaction:  # never hand out a connection with work still open
            conn.execute("ROLLBACK")
        try:
            self._idle.put_nowait(conn)
        except queue.Full:
            conn.close()

    def connect(self) -> sqlite3.Connection:
        self.connections_opened += 1
        # isolation_level=None means autocommit: we issue BEGIN and COMMIT ourselves.
        conn = sqlite3.connect(self.path, timeout=10, isolation_level=None, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 10000")
        return conn

    @contextlib.contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """BEGIN IMMEDIATE takes the write lock up front, so two writers never deadlock."""
        conn = self._acquire()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            self._release(conn)

    @contextlib.contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        conn = self._acquire()
        try:
            yield conn
        finally:
            self._release(conn)

    def migrate(self) -> list[str]:
        """Apply every migrations/*.sql file that has not run yet, in name order."""
        conn = self.connect()
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
            )
            applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
            done = []
            for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
                if path.stem in applied:
                    continue
                script = (
                    "BEGIN IMMEDIATE;\n"
                    + path.read_text()
                    + f"\nINSERT INTO schema_migrations (version, applied_at) VALUES ('{path.stem}', '{clock.iso()}');\n"
                    + "COMMIT;"
                )
                try:
                    conn.executescript(script)
                except BaseException:
                    if conn.in_transaction:
                        conn.execute("ROLLBACK")
                    raise
                done.append(path.stem)
            return done
        finally:
            conn.close()
