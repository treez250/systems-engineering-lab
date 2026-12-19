"""Module 04 acceptance checks: the slow queries use indexes, and you did not over-index.

These need the lab database (see the module 04 lab, stage 1). Without it they are skipped.
"""

import importlib.util
import sys
import unittest
from pathlib import Path

LAB = Path(__file__).resolve().parents[2] / "labs" / "04-postgres"
spec = importlib.util.spec_from_file_location("lab04_pg", LAB / "pg.py")
pg = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = pg
spec.loader.exec_module(pg)

AVAILABLE, WHY = pg.available()


def seq_scans(plan):
    return [n for n in pg.nodes(plan) if n["Node Type"] == "Seq Scan" and n.get("Relation Name") == "call_sessions"]


@unittest.skipUnless(AVAILABLE, f"lab database not reachable: {WHY}")
class IndexTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.queries = pg.queries()
        cls.plans = {name: pg.explain_json(sql)["Plan"] for name, sql in cls.queries.items() if name != "Q4"}

    def test_no_query_reads_the_whole_table(self):
        for name, plan in self.plans.items():
            with self.subTest(query=name):
                self.assertEqual(seq_scans(plan), [], f"{name} still scans every row: {pg.describe(plan)}")

    def test_live_wallboard_uses_a_partial_index(self):
        used = {n.get("Index Name") for n in pg.nodes(self.plans["Q2"]) if n.get("Index Name")}
        partial = set(pg.run("SELECT indexname FROM pg_indexes WHERE tablename = 'call_sessions' "
                             "AND indexdef LIKE '% WHERE %'").split())
        self.assertTrue(used & partial, "Q2 should use a small partial index on the active statuses")

    def test_billing_query_is_answered_from_the_index_alone(self):
        types = {n["Node Type"] for n in pg.nodes(self.plans["Q3"])}
        self.assertIn("Index Only Scan", types, "INCLUDE the column Q3 sums, so Postgres never visits the table")

    def test_at_most_four_extra_indexes(self):
        count = int(pg.run("SELECT count(*) FROM pg_indexes WHERE tablename = 'call_sessions' AND indexname <> 'call_sessions_pkey'"))
        self.assertLessEqual(count, 4, "every index slows every insert; serve all five queries with four or fewer")


@unittest.skipUnless(AVAILABLE, f"lab database not reachable: {WHY}")
class KeysetChallengeTest(unittest.TestCase):
    def test_deep_page_costs_the_same_as_the_first(self):
        text = "\n".join(l for l in (LAB / "keyset.sql").read_text().splitlines() if not l.startswith("--"))
        sql = text.strip().rstrip(";")
        self.assertNotIn("OFFSET", sql.upper(), "keyset pagination does not skip rows with OFFSET")
        result = pg.explain_json(sql)
        self.assertEqual(seq_scans(result["Plan"]), [])
        self.assertLess(pg.buffers(result["Plan"]), 100, "a page of 20 rows should touch a handful of pages")
        rows = pg.run(sql).splitlines()
        self.assertEqual(len(rows), 20)


if __name__ == "__main__":
    unittest.main()
