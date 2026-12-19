"""Two real CallHub versions behind a weighted router, for module 19. Provided.

v1 is healthy. v2 is healthy, or broken (a share of its requests fail), as the experiment chooses.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT, ROOT / "apps" / "callhub"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from tests.support import LabServer  # noqa: E402


class Traffic:
    def __init__(self, v2_error_rate: float = 0.0, seed: int = 19):
        self.servers = {"v1": LabServer().__enter__(), "v2": LabServer(fault_rate=v2_error_rate).__enter__()}
        self.weights = {"v1": 100, "v2": 0}
        self.rng = random.Random(seed)
        self.history: list[dict] = []

    def set_weights(self, weights: dict[str, int]) -> None:
        if sorted(weights) != ["v1", "v2"] or sum(weights.values()) != 100 or min(weights.values()) < 0:
            raise ValueError(f"weights must be v1 and v2, at least 0, summing to 100: {weights}")
        self.weights = dict(weights)
        self.history.append(dict(weights))

    def run(self, n: int) -> dict:
        seen = {"v1": {"requests": 0, "errors": 0}, "v2": {"requests": 0, "errors": 0}}
        for _ in range(n):
            version = "v1" if self.rng.random() * 100 < self.weights["v1"] else "v2"
            status = self.servers[version].call("POST", "/v1/call-sessions", {"destination": "queue:deploys"}).status
            seen[version]["requests"] += 1
            seen[version]["errors"] += status >= 500
        return seen

    def close(self) -> None:
        for server in self.servers.values():
            server.__exit__(None, None, None)
