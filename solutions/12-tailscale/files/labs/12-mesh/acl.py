"""Who may talk to whom: identity-based access rules, Tailscale style.

REFERENCE SOLUTION for the module 12 challenge.
"""

from __future__ import annotations


def matches(policy: dict, target: str, node: dict) -> bool:
    tags = node.get("tags") or []
    if target == "*":
        return True
    if target.startswith("tag:"):
        return target in tags
    if tags:                       # tagged nodes act as their tags, never as a person
        return False
    if target.startswith("group:"):
        return node.get("user") in policy.get("groups", {}).get(target, [])
    return node.get("user") == target


def port_allowed(spec: str, port: int) -> bool:
    for part in spec.split(","):
        part = part.strip()
        if part == "*":
            return True
        if "-" in part:
            low, high = (int(x) for x in part.split("-", 1))
            if low <= port <= high:
                return True
        elif part.isdigit() and int(part) == port:
            return True
    return False


def allowed(policy: dict, src: dict, dst: dict, port: int) -> bool:
    for rule in policy.get("acls", []):
        if rule.get("action") != "accept":
            continue
        if not any(matches(policy, s, src) for s in rule.get("src", [])):
            continue
        for entry in rule.get("dst", []):
            target, _, ports = entry.rpartition(":")
            if matches(policy, target, dst) and port_allowed(ports, port):
                return True
    return False


def _any_port(policy: dict, src: dict, dst: dict) -> bool:
    for rule in policy.get("acls", []):
        if rule.get("action") == "accept" and any(matches(policy, s, src) for s in rule.get("src", [])):
            if any(matches(policy, e.rpartition(":")[0], dst) for e in rule.get("dst", [])):
                return True
    return False


def can_see(policy: dict, a: dict, b: dict) -> bool:
    return _any_port(policy, a, b) or _any_port(policy, b, a)
