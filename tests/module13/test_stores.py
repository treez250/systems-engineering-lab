"""Module 13 acceptance checks: each question answered correctly by the right kind of store."""

import importlib.util
import sqlite3
import sys
import tempfile
import unittest
from collections import deque
from pathlib import Path

from tests.support import ROOT

LAB = ROOT / "labs" / "13-databases"
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))
import baseline  # noqa: E402
import dataset  # noqa: E402

spec = importlib.util.spec_from_file_location("lab13_stores", LAB / "stores.py")
stores = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = stores
spec.loader.exec_module(stores)

DAY, START = dataset.DAY, dataset.START


class StoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        path = dataset.build(Path(cls.tmp.name) / "lab13.db", calls=6000, numbers=1500, edges=6000)
        cls.conn = sqlite3.connect(path)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()
        cls.tmp.cleanup()

    def ids_with(self, intent):
        return {r[0] for r in self.conn.execute("SELECT DISTINCT call_id FROM labels WHERE intent = ?", (intent,))}

    def test_search_uses_an_inverted_index_and_agrees(self):
        stores.build_search_index(self.conn)
        plans = []
        self.conn.set_trace_callback(plans.append)
        found = stores.search(self.conn, ["refund", "cancel"])
        self.conn.set_trace_callback(None)
        self.assertEqual(found, baseline.search_like(self.conn, ["refund", "cancel"]))
        self.assertTrue(found)
        self.assertTrue(any("MATCH" in sql.upper() for sql in plans), "query the FTS index with MATCH, not LIKE")
        self.assertEqual(stores.search(self.conn, ['refund"']), stores.search(self.conn, ["refund"]),
                         "user text is data, not query syntax: a stray quote must not break the query")

    def test_graph_in_one_query(self):
        start = "+15550000042"
        expected, seen, queue = set(), {start}, deque([(start, 0)])
        adjacency = {}
        for a, b in self.conn.execute("SELECT a, b FROM contacts"):
            adjacency.setdefault(a, []).append(b)
        while queue:
            node, depth = queue.popleft()
            if depth == 3:
                continue
            for nxt in adjacency.get(node, []):
                if nxt not in seen:
                    seen.add(nxt)
                    expected.add(nxt)
                    queue.append((nxt, depth + 1))
        queries = []
        self.conn.set_trace_callback(queries.append)
        found = stores.within_hops(self.conn, start, 3)
        self.conn.set_trace_callback(None)
        self.assertEqual(found, expected)
        self.assertEqual(len(queries), 1, "one recursive query, not one query per number")

    def test_rollup_answers_without_touching_calls(self):
        stores.build_rollup(self.conn, START)
        end = START + 20 * DAY
        queries = []
        self.conn.set_trace_callback(queries.append)
        mine = stores.minutes_by_queue(self.conn, START, end)
        self.conn.set_trace_callback(None)
        self.assertEqual(mine, baseline.minutes_by_queue_scan(self.conn, START, end))
        self.assertFalse(any(" calls" in q.lower() for q in queries), "read the rollup, not the calls table")

    def test_vector_search_finds_meaning_not_just_words(self):
        docs = dict(self.conn.execute("SELECT id, transcript FROM calls"))
        refund = self.ids_with("refund")
        hits = stores.top_k("customer wants their money back", docs, 40)
        self.assertEqual(len(hits), 40)
        self.assertTrue(all(h in refund for h in hits), "the nearest transcripts should all be about money back")
        self.assertTrue(any("refund" not in docs[h] for h in hits), "and some never say the word refund")
        self.assertEqual(stores.embed("nothing known here"), [0.0] * 5)
        self.assertEqual(stores.cosine([0.0] * 5, [1.0] * 5), 0.0)
        self.assertAlmostEqual(stores.cosine([1.0, 0, 0, 0, 0], [2.0, 0, 0, 0, 0]), 1.0)


class CacheTest(unittest.TestCase):
    def test_expiry_and_lru_eviction(self):
        now = [0.0]
        cache = stores.TTLCache(max_items=3, clock=lambda: now[0])
        cache.set("a", 1, 10)
        cache.set("b", 2, 10)
        cache.set("c", 3, 1)
        self.assertEqual(cache.get("a"), 1)          # a is now the most recently used
        cache.set("d", 4, 10)                         # evicts b, the least recently used
        self.assertIsNone(cache.get("b"))
        self.assertEqual((cache.get("a"), cache.get("d")), (1, 4))
        now[0] = 2.0
        self.assertIsNone(cache.get("c"), "c expired after 1 second")
        self.assertEqual(len(cache), 2)


class FusionChallengeTest(unittest.TestCase):
    def test_reciprocal_rank_fusion(self):
        fused = stores.reciprocal_rank_fusion([[1, 2, 3], [3, 1, 4]], k=60)
        self.assertEqual(fused[:2], [1, 3], "1 and 3 appear in both lists; 1 ranks higher overall")
        self.assertEqual(set(fused), {1, 2, 3, 4})
        self.assertEqual(stores.reciprocal_rank_fusion([[7], [5]]), [5, 7], "equal scores: lower id first")


if __name__ == "__main__":
    unittest.main()
