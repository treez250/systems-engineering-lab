"""Each question, answered by the kind of database built for it.

REFERENCE SOLUTION for module 13. Explanation: modules/13-databases/solution.md
"""

from __future__ import annotations

import math
import re
import sqlite3
import time
from collections import OrderedDict
from typing import Callable, Hashable

from toy_embeddings import CONCEPTS, DIMENSIONS


def build_search_index(conn: sqlite3.Connection) -> None:
    conn.execute("DROP TABLE IF EXISTS call_search")
    conn.execute("CREATE VIRTUAL TABLE call_search USING fts5(transcript, content='calls', content_rowid='id')")
    conn.execute("INSERT INTO call_search(call_search) VALUES ('rebuild')")


def search(conn: sqlite3.Connection, words: list[str]) -> set[int]:
    query = " AND ".join('"' + w.replace('"', '""') + '"' for w in words)  # quote: user text is not query syntax
    return {r[0] for r in conn.execute("SELECT rowid FROM call_search WHERE call_search MATCH ?", (query,))}


def within_hops(conn: sqlite3.Connection, start: str, hops: int) -> set[str]:
    rows = conn.execute(
        """WITH RECURSIVE reach(number, depth) AS (
               SELECT ?, 0
               UNION
               SELECT c.b, r.depth + 1 FROM contacts c JOIN reach r ON c.a = r.number WHERE r.depth < ?
           )
           SELECT DISTINCT number FROM reach WHERE number <> ?""",
        (start, hops, start))
    return {r[0] for r in rows}


def build_rollup(conn: sqlite3.Connection, start: int) -> None:
    conn.execute("DROP TABLE IF EXISTS minutes_rollup")
    conn.execute(
        "CREATE TABLE minutes_rollup AS SELECT queue, (created_at - ?) / 86400 AS day, "
        "SUM(duration_seconds) / 60.0 AS minutes FROM calls WHERE created_at >= ? GROUP BY queue, day",
        (start, start))
    conn.execute("CREATE INDEX minutes_rollup_day ON minutes_rollup (day)")


def minutes_by_queue(conn: sqlite3.Connection, start: int, end: int) -> dict[tuple[str, int], float]:
    first, last = 0, (end - start) // 86400
    rows = conn.execute("SELECT queue, day, minutes FROM minutes_rollup WHERE day >= ? AND day < ?", (first, last))
    return {(q, d): round(m, 3) for q, d, m in rows}


class TTLCache:
    def __init__(self, max_items: int, clock: Callable[[], float] = time.monotonic):
        self.max_items = max_items
        self.clock = clock
        self._items: OrderedDict[Hashable, tuple[object, float]] = OrderedDict()

    def set(self, key: Hashable, value, ttl_seconds: float) -> None:
        self._items[key] = (value, self.clock() + ttl_seconds)
        self._items.move_to_end(key)
        while len(self._items) > self.max_items:
            self._items.popitem(last=False)          # evict the least recently used

    def get(self, key: Hashable):
        entry = self._items.get(key)
        if entry is None:
            return None
        value, expires = entry
        if self.clock() >= expires:
            del self._items[key]                     # lazy expiry, like Redis on read
            return None
        self._items.move_to_end(key)
        return value

    def __len__(self) -> int:
        now = self.clock()
        return sum(1 for _, expires in self._items.values() if expires > now)


def embed(text: str) -> list[float]:
    vectors = [CONCEPTS[w] for w in re.findall(r"[a-z]+", text.lower()) if w in CONCEPTS]
    if not vectors:
        return [0.0] * DIMENSIONS
    mean = [sum(v[i] for v in vectors) / len(vectors) for i in range(DIMENSIONS)]
    norm = math.sqrt(sum(x * x for x in mean))
    return [x / norm for x in mean] if norm else [0.0] * DIMENSIONS


def cosine(a: list[float], b: list[float]) -> float:
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    if not na or not nb:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def top_k(query: str, docs: dict[int, str], k: int) -> list[int]:
    q = embed(query)
    scored = sorted(((-cosine(q, embed(text)), doc_id) for doc_id, text in docs.items()))
    return [doc_id for _, doc_id in scored[:k]]


def reciprocal_rank_fusion(rankings: list[list[int]], k: int = 60) -> list[int]:
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return [doc_id for doc_id, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))]
