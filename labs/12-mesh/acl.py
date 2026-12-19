"""Who may talk to whom: identity-based access rules, Tailscale style.

MODULE 12 CHALLENGE - you write these functions. Tests: ./lab check 12

A node is {"name": "callhub-server", "user": "alice@example.com", "tags": ["tag:callhub"]}.
A tagged node acts as its tags, not as the person who set it up: its user is ignored.

A policy:
{
  "groups": {"group:eng": ["alice@example.com", "bob@example.com"]},
  "acls": [
    {"action": "accept", "src": ["group:eng"],   "dst": ["tag:callhub:8080,443"]},
    {"action": "accept", "src": ["tag:monitor"], "dst": ["tag:callhub:9100-9200"]},
    {"action": "accept", "src": ["carol@example.com"], "dst": ["*:22"]}
  ]
}

Rules:
  * Default deny. Only an "accept" rule allows anything.
  * A src or dst target is "*" (every node), a user ("x@example.com", untagged nodes of that user),
    a group ("group:x", untagged nodes whose user is in it) or a tag ("tag:x", nodes with that tag).
  * A dst entry is "<target>:<ports>". Ports are "*", one port, a range "9100-9200", or a comma list
    of those. Split target and ports at the LAST colon.
"""

from __future__ import annotations


def matches(policy: dict, target: str, node: dict) -> bool:
    """True if node is one of the nodes that target names."""
    raise NotImplementedError("Module 12 challenge: implement matches()")


def port_allowed(spec: str, port: int) -> bool:
    """True if port is inside a ports spec such as "*", "22", "9100-9200" or "80,443"."""
    raise NotImplementedError("Module 12 challenge: implement port_allowed()")


def allowed(policy: dict, src: dict, dst: dict, port: int) -> bool:
    """True if some accept rule lets src open a connection to dst on port."""
    raise NotImplementedError("Module 12 challenge: implement allowed()")


def can_see(policy: dict, a: dict, b: dict) -> bool:
    """True if a should learn b's addresses: a may reach b on some port, or b may reach a.
    The coordination server uses this, so a node never learns about peers it has no business with."""
    raise NotImplementedError("Module 12 challenge: implement can_see()")
