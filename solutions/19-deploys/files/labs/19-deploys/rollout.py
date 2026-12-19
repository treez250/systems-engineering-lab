"""Canary releases: send a little traffic to the new version, watch it, then more, or roll back.

REFERENCE SOLUTION for module 19. Explanation: modules/19-deploys/solution.md
"""

from __future__ import annotations


def canary(traffic, steps=(5, 25, 50, 100), requests_per_step: int = 200, max_error_rate: float = 0.02) -> dict:
    total = errors = 0
    weights = {"v1": 100, "v2": 0}
    for percent in steps:
        weights = {"v1": 100 - percent, "v2": percent}
        traffic.set_weights(weights)
        seen = traffic.run(requests_per_step)
        total += sum(v["requests"] for v in seen.values())
        errors += sum(v["errors"] for v in seen.values())
        v2 = seen["v2"]
        if v2["requests"] and v2["errors"] / v2["requests"] > max_error_rate:
            weights = {"v1": 100, "v2": 0}
            traffic.set_weights(weights)            # roll back: one weight change, no redeploy
            return {"result": "rolled_back", "weights": weights, "requests": total, "customer_errors": errors}
    return {"result": "promoted", "weights": weights, "requests": total, "customer_errors": errors}
