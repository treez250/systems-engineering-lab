"""Canary releases: send a little traffic to the new version, watch it, then more, or roll back.

MODULE 19 (containers and deploys) - you write canary(). Tests: ./lab check 19

Azure Container Apps does exactly this with revisions and traffic weights:
  az containerapp ingress traffic set --revision-weight <old>=95 <new>=5
Here, `traffic` stands in for that. It is provided:
  traffic.set_weights({"v1": 95, "v2": 5})   percentages, summing to 100
  traffic.run(n)                             sends n requests at those weights and returns
                                             {"v1": {"requests": int, "errors": int}, "v2": {...}}
                                             (errors = 5xx responses, which customers saw)
"""

from __future__ import annotations


def canary(traffic, steps=(5, 25, 50, 100), requests_per_step: int = 200, max_error_rate: float = 0.02) -> dict:
    """Move v2 through `steps` (its percentage of traffic). After each step, if v2's error rate
    (errors / requests, over that step) is above max_error_rate, put all traffic back on v1 and stop.

    Return {"result": "promoted" or "rolled_back", "weights": the final weights,
            "requests": total requests sent, "customer_errors": total errors across both versions}.

    STARTER VERSION: a big-bang deploy. Everything moves to v2 at once, and stays there.
    """
    traffic.set_weights({"v1": 0, "v2": 100})
    seen = traffic.run(requests_per_step * len(steps))
    return {"result": "promoted", "weights": {"v1": 0, "v2": 100},
            "requests": sum(v["requests"] for v in seen.values()),
            "customer_errors": sum(v["errors"] for v in seen.values())}
