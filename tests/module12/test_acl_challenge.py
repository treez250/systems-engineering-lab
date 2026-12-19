"""Module 12 challenge checks: default-deny, identity-based access rules."""

import importlib.util
import sys
import unittest

from tests.support import ROOT

LAB = ROOT / "labs" / "12-mesh"
if str(LAB) not in sys.path:
    sys.path.insert(0, str(LAB))
import sim  # noqa: E402

spec = importlib.util.spec_from_file_location("lab12_acl", LAB / "acl.py")
acl = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = acl
spec.loader.exec_module(acl)

POLICY = {
    "groups": {"group:eng": ["alice@example.com", "bob@example.com"]},
    "acls": [
        {"action": "accept", "src": ["group:eng"], "dst": ["tag:callhub:8080,443"]},
        {"action": "accept", "src": ["tag:monitor"], "dst": ["tag:callhub:9100-9200"]},
        {"action": "accept", "src": ["carol@example.com"], "dst": ["*:22"]},
    ],
}
NODES = {
    "alice": {"name": "alice-laptop", "user": "alice@example.com", "tags": []},
    "bob": {"name": "bob-phone", "user": "bob@example.com", "tags": []},
    "carol": {"name": "carol-laptop", "user": "carol@example.com", "tags": []},
    "callhub": {"name": "callhub-server", "user": "alice@example.com", "tags": ["tag:callhub"]},
    "callhub2": {"name": "callhub-2", "user": "alice@example.com", "tags": ["tag:callhub"]},
    "monitor": {"name": "monitor", "user": "dave@example.com", "tags": ["tag:monitor"]},
    "db": {"name": "db", "user": "dave@example.com", "tags": ["tag:db"]},
}
N = NODES


class AclTest(unittest.TestCase):
    def test_ports(self):
        self.assertTrue(acl.port_allowed("*", 5))
        self.assertTrue(acl.port_allowed("80,443", 443))
        self.assertTrue(acl.port_allowed("9100-9200", 9200))
        self.assertFalse(acl.port_allowed("9100-9200", 9201))
        self.assertFalse(acl.port_allowed("22", 2222))

    def test_groups_tags_and_ports(self):
        self.assertTrue(acl.allowed(POLICY, N["alice"], N["callhub"], 8080))
        self.assertTrue(acl.allowed(POLICY, N["bob"], N["callhub"], 443))
        self.assertFalse(acl.allowed(POLICY, N["bob"], N["callhub"], 22))
        self.assertTrue(acl.allowed(POLICY, N["monitor"], N["callhub"], 9150))
        self.assertFalse(acl.allowed(POLICY, N["monitor"], N["callhub"], 9201))
        self.assertTrue(acl.allowed(POLICY, N["carol"], N["db"], 22), "* means every node")
        self.assertFalse(acl.allowed(POLICY, N["alice"], N["db"], 8080))

    def test_default_deny(self):
        self.assertFalse(acl.allowed({"acls": []}, N["alice"], N["bob"], 22))
        self.assertFalse(acl.allowed(POLICY, N["callhub"], N["alice"], 8080), "rules are one-way")

    def test_a_tagged_node_is_not_its_owner(self):
        self.assertFalse(acl.allowed(POLICY, N["callhub"], N["callhub2"], 8080),
                         "callhub-server was set up by alice, but as a tagged node it is not in group:eng")

    def test_visibility_goes_both_ways(self):
        self.assertTrue(acl.can_see(POLICY, N["callhub"], N["alice"]))
        self.assertTrue(acl.can_see(POLICY, N["alice"], N["callhub"]))
        self.assertFalse(acl.can_see(POLICY, N["alice"], N["bob"]))
        self.assertFalse(acl.can_see(POLICY, N["bob"], N["db"]))

    def test_the_coordinator_hides_peers_you_may_not_reach(self):
        sys.path.insert(0, str(LAB))
        tspec = importlib.util.spec_from_file_location("lab12_traversal_for_acl", LAB / "traversal.py")
        traversal = importlib.util.module_from_spec(tspec)
        tspec.loader.exec_module(traversal)
        world = sim.build_world(traversal.Traversal, visible=lambda a, b: acl.can_see(POLICY, N[a], N[b]))
        for key, city in (("alice", "rochester"), ("bob", "chicago"), ("callhub", "new-york"), ("db", "toronto")):
            sim.add_node(world, key, city, "easy", seed=len(key))
        world.net.run(2000)
        self.assertIn("callhub", world.nodes["alice"].links)
        self.assertNotIn("db", world.nodes["bob"].links, "bob may not reach db, so he must never learn its addresses")
        self.assertNotIn("bob", world.nodes["alice"].links)


if __name__ == "__main__":
    unittest.main()
