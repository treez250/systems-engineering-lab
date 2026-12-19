"""Module 15 acceptance checks: no lost updates, and replicas that never show you the past."""

import importlib.util
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from tests.support import ROOT

LAB = ROOT / "labs" / "15-transactions"
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))


def load(name):
    spec = importlib.util.spec_from_file_location(f"lab15_{name}", LAB / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


credits = load("credits")
replication = load("replication")
oncall = load("oncall")


def race(spend, threads=10, tries=15, start=500, price=10):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "c.db"
        credits.setup(path, "acme", start)
        results, errors = [], []

        def worker():
            conn = credits.connect(path)
            for _ in range(tries):
                try:
                    results.append(spend(conn, "acme", price))
                except Exception as exc:  # noqa: BLE001
                    errors.append(exc)
            conn.close()

        pool = [threading.Thread(target=worker) for _ in range(threads)]
        for t in pool:
            t.start()
        for t in pool:
            t.join()
        conn = credits.connect(path)
        final = credits.balance(conn, "acme")
        conn.close()
        if errors and isinstance(errors[0], NotImplementedError):
            raise errors[0]
        return sum(results), final, errors


class CreditsTest(unittest.TestCase):
    def check(self, spend):
        ok, final, errors = race(spend)
        self.assertEqual(errors, [], "no request may fail")
        self.assertEqual(ok, 50, "exactly 50 spends of 10 fit in 500")
        self.assertEqual(final, 0)
        self.assertEqual(ok * 10, 500 - final, "every credit spent was paid for")

    def test_atomic_update(self):
        self.check(credits.spend_atomic)

    def test_optimistic_concurrency(self):
        self.check(credits.spend_optimistic)

    def test_refuses_when_the_balance_is_too_low(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.db"
            credits.setup(path, "acme", 5)
            conn = credits.connect(path)
            self.assertFalse(credits.spend_atomic(conn, "acme", 10))
            self.assertFalse(credits.spend_optimistic(conn, "acme", 10))
            self.assertEqual(credits.balance(conn, "acme"), 5)
            conn.close()


class ReplicationTest(unittest.TestCase):
    def test_read_your_writes_and_monotonic_reads(self):
        result = replication.simulate(replication.Router)
        self.assertEqual(result["stale_own_writes"], 0, "after you write, you must see your write")
        self.assertEqual(result["went_back_in_time"], 0, "never show a session something older than it saw")
        self.assertGreaterEqual(result["replica_share"], 0.2, "still send reads to replicas when they are fresh enough")


def postgres_reachable():
    try:
        cmd, dsn = oncall.psql_command()
        return subprocess.run([*cmd, dsn, "-X", "-c", "SELECT 1"], capture_output=True, timeout=10).returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


@unittest.skipUnless(postgres_reachable(), "PostgreSQL not reachable: start module 4's database to run the challenge check")
class WriteSkewChallengeTest(unittest.TestCase):
    def test_the_rule_holds_at_every_isolation_level(self):
        body = (LAB / "oncall_fix.sql").read_text()
        for level in ("READ COMMITTED", "REPEATABLE READ", "SERIALIZABLE"):
            with self.subTest(level=level):
                self.assertGreaterEqual(oncall.run(level, body)["on_call_after"], 1)


if __name__ == "__main__":
    unittest.main()
