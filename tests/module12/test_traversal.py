"""Module 12 acceptance checks: reach any peer, relay first, direct whenever the NATs allow it."""

import importlib.util
import sys
import unittest

from tests.support import ROOT

LAB = ROOT / "labs" / "12-mesh"
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))
import sim  # noqa: E402

spec = importlib.util.spec_from_file_location("lab12_traversal", LAB / "traversal.py")
traversal = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = traversal
spec.loader.exec_module(traversal)
Traversal = traversal.Traversal

DIRECT = [("none", "none"), ("none", "easy"), ("none", "hard"), ("easy", "easy")]
RELAYED = [("easy", "hard"), ("hard", "hard")]


def both(result):
    return result["a->b"], result["b->a"]


class MatrixTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {pair: sim.run_pair(Traversal, *pair) for pair in DIRECT + RELAYED}
        cls.lan = sim.run_pair(Traversal, "easy", "easy", same_lan=True)

    def test_every_pair_connects_both_ways(self):
        for pair, result in self.results.items():
            for direction in both(result):
                with self.subTest(pair=pair):
                    self.assertGreaterEqual(direction["delivered_after_warmup"], 0.99,
                                            f"{pair}: every packet after the first 2 s should arrive")

    def test_direct_when_the_nats_allow_it(self):
        for pair in DIRECT:
            for direction in both(self.results[pair]):
                with self.subTest(pair=pair):
                    self.assertNotIn(direction["route"], ("relay", "none"), f"{pair} can go direct: ping both ways at once")
                    self.assertFalse(direction["route"].startswith("192.168."), "a private address is not reachable from outside")

    def test_relay_when_both_cannot_be_punched(self):
        for pair in RELAYED:
            for direction in both(self.results[pair]):
                with self.subTest(pair=pair):
                    self.assertEqual(direction["route"], "relay")

    def test_the_relay_carries_traffic_before_the_direct_path_is_ready(self):
        a_to_b = self.results[("easy", "easy")]["a->b"]
        self.assertLess(a_to_b["first_ms"], a_to_b["first_direct_ms"], "start on the relay; do not wait for the direct path")
        self.assertLess(a_to_b["first_ms"], 400)
        self.assertLess(a_to_b["first_direct_ms"], 1500, "ping every candidate quickly while searching")

    def test_direct_is_faster_than_the_relay(self):
        direct = self.results[("easy", "easy")]["a->b"]["latency_ms"]
        relayed = self.results[("easy", "hard")]["a->b"]["latency_ms"]
        self.assertLess(direct, relayed)

    def test_same_home_network_uses_the_lan(self):
        for direction in both(self.lan):
            self.assertTrue(direction["route"].startswith("192.168."), "the lowest round trip is the home network")
            self.assertLess(direction["latency_ms"], 2)


class ResilienceTest(unittest.TestCase):
    def test_a_laptop_changes_networks_mid_call(self):
        result = sim.run_roaming(Traversal)
        for key in ("a->b", "b->a"):
            with self.subTest(direction=key):
                self.assertLess(result[key]["lost"], 120, "notice a dead direct path within about 2 s and fall back")
                self.assertIsNotNone(result[key]["direct_again_after_ms"], "find the new direct path")
                self.assertLess(result[key]["direct_again_after_ms"], 4000)

    def test_existing_connections_survive_a_control_plane_outage(self):
        result = sim.run_outage(Traversal)
        self.assertGreaterEqual(result["a->b after outage"]["delivered"], 340, "the data path must not need the coordinator")
        self.assertFalse(result["c->a"]["knows_a"], "a new node cannot learn about peers while the coordinator is down")


class RuleTest(unittest.TestCase):
    def make(self):
        sent = []
        clock = {"now": 0.0}
        t = Traversal("me", "peer", lambda addr, kind, body: sent.append((addr, kind, body)), lambda: clock["now"])
        return t, sent, clock

    def test_no_path_until_the_peer_is_known(self):
        t, _, _ = self.make()
        self.assertIsNone(t.route())

    def test_a_ping_is_answered_to_the_address_it_came_from(self):
        t, sent, _ = self.make()
        t.on_endpoints([sim.Addr("100.64.0.1", 1000)])
        src = sim.Addr("100.64.0.1", 54321)
        t.on_probe(src, "x1")
        self.assertIn((src, "pong", {"txid": "x1"}), sent)


if __name__ == "__main__":
    unittest.main()
