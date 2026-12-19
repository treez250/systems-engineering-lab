"""Module 18 acceptance checks: each attack is blocked, and legitimate use still works."""

import importlib.util
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path

from tests.support import ROOT

LAB = ROOT / "labs" / "18-security"
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))


def load(name):
    spec = importlib.util.spec_from_file_location(f"lab18_{name}", LAB / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


handlers = load("handlers")
app_mod = load("app")
SECRET = b"k" * 32


class HandlerTest(unittest.TestCase):
    def setUp(self):
        self.db = app_mod.build_db(handlers)

    def test_search_is_not_injectable_and_still_works(self):
        self.assertEqual(len(handlers.search_calls(self.db, "tenant-a", "billing")), 10)
        for attack in ("x' OR 1=1 --", "' UNION SELECT name, tenant, password_hash FROM users --"):
            with self.subTest(attack=attack):
                try:
                    rows = handlers.search_calls(self.db, "tenant-a", attack)
                except sqlite3.Error:
                    rows = []
                self.assertTrue(all(r["tenant"] == "tenant-a" for r in rows), "never another tenant's rows")
                self.assertFalse(any("pbkdf2" in str(r) or len(str(r.get("note"))) == 64 for r in rows))
        self.assertEqual(handlers.search_calls(self.db, "tenant-a", "100%"), [], "a % in the text is a literal %")

    def test_recordings_belong_to_their_tenant(self):
        self.assertEqual(handlers.get_recording(self.db, "tenant-a", 1)["tenant"], "tenant-a")
        self.assertIsNone(handlers.get_recording(self.db, "tenant-a", 2), "tenant-b's recording must look like it does not exist")

    def test_passwords_are_salted_slow_and_compared_safely(self):
        a, b = handlers.hash_password("same password"), handlers.hash_password("same password")
        self.assertNotEqual(a, b, "a random salt makes equal passwords hash differently")
        scheme, iterations, salt, digest = a.split("$")
        self.assertEqual((scheme, int(iterations), len(bytes.fromhex(salt))), ("pbkdf2_sha256", handlers.ITERATIONS, 16))
        self.assertTrue(handlers.verify_password("same password", a))
        self.assertFalse(handlers.verify_password("Same password", a))
        self.assertFalse(handlers.verify_password("x", "not-a-hash"))
        source = (LAB / "handlers.py").read_text()
        self.assertIn("compare_digest", source, "compare secrets in constant time")

    def test_tokens(self):
        now = time.time()
        good = handlers.make_token("alice", "tenant-a", SECRET, now=now)
        self.assertEqual(handlers.verify_token(good, SECRET, now=now + 10)["tenant"], "tenant-a")
        self.assertIsNone(handlers.verify_token(good, b"x" * 32, now=now), "wrong key")
        self.assertIsNone(handlers.verify_token(good, SECRET, now=now + 4000), "expired")
        h, p, _ = good.split(".")
        none_header = handlers._b64(b'{"alg":"none","typ":"JWT"}')
        self.assertIsNone(handlers.verify_token(f"{none_header}.{p}.", SECRET, now=now), "alg none must be refused")
        tampered = handlers._b64(b'{"sub":"alice","tenant":"tenant-b","exp":9999999999}')
        self.assertIsNone(handlers.verify_token(f"{h}.{tampered}.{good.split('.')[2]}", SECRET, now=now), "changed claims")

    def test_rate_limiter(self):
        clock = [0.0]
        limiter = handlers.RateLimiter(capacity=5, refill_per_second=0.1, clock=lambda: clock[0])
        self.assertEqual([limiter.allow("login:1.2.3.4:bob") for _ in range(7)], [True] * 5 + [False] * 2)
        self.assertTrue(limiter.allow("login:1.2.3.4:alice"), "each key has its own bucket")
        clock[0] += 10
        self.assertTrue(limiter.allow("login:1.2.3.4:bob"), "one try back after 10 s")
        self.assertFalse(limiter.allow("login:1.2.3.4:bob"))


class AttackTest(unittest.TestCase):
    def test_every_attack_is_blocked_end_to_end(self):
        attack = load("attack")
        results = attack.run()
        self.assertEqual([name for name, succeeded, _ in results if succeeded], [])


class SecretScanChallengeTest(unittest.TestCase):
    def test_finds_planted_secrets_and_ignores_placeholders(self):
        scanner = load("secrets_scan")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app").mkdir()
            key_id = "AKIA" + "Q7XW3LKD9PZM2VNB"                  # built at runtime: not a real key, not in the repo as one
            word, strong = "pass" + "word", "R7#kq9" + "Lz!vX2mP4w"   # assembled here so this file holds no secret-shaped line
            (root / "app" / "config.py").write_text(
                f'region = "eastus2"\naws_key_id = "{key_id}"\n'
                f'db_{word} = "{strong}"\nplaceholder_{word} = "changeme_changeme"\n')
            (root / "deploy.pem").write_text("-----BEGIN " + "RSA PRIVATE KEY-----\nabc\n")
            (root / "var").mkdir()
            (root / "var" / "ignored.env").write_text("api_" + 'key = "' + "Zq8#nL2v" + '!pR9wT4k"\n')
            self.assertEqual(scanner.scan(root), [("app/config.py", 2, "aws-access-key"),
                                                  ("app/config.py", 3, "high-entropy-secret"),
                                                  ("deploy.pem", 1, "private-key")])

    def test_this_repository_is_clean(self):
        scanner = load("secrets_scan")
        self.assertEqual(scanner.scan(ROOT), [], "nothing in this repository should look like a real secret")


if __name__ == "__main__":
    unittest.main()
