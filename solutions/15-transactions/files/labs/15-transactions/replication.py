"""A primary database and two read replicas that lag behind it, in simulated time.

REFERENCE SOLUTION for module 15.

Every write gets a log sequence number (LSN) from the primary. Each replica applies the log
`lag_ms` after the write happened. A replica's applied_lsn says how far it has caught up.

Guarantees to give each session (a user's browser, a client app):
  read-your-writes  after you write, your reads see that write (or something newer)
  monotonic reads   you never see a value older than one you already saw
Send as many reads as possible to replicas: that is why they exist.
"""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, field


class Primary:
    name = "primary"

    def __init__(self) -> None:
        self.log: list[tuple[int, float, str, str]] = []   # (lsn, time written, key, value)
        self.data: dict[str, tuple[int, str]] = {}
        self.applied_lsn = 0

    def write(self, now: float, key: str, value: str) -> int:
        lsn = len(self.log) + 1
        self.log.append((lsn, now, key, value))
        self.data[key] = (lsn, value)
        self.applied_lsn = lsn
        return lsn

    def get(self, key: str) -> tuple[int, str] | None:
        return self.data.get(key)


class Replica:
    def __init__(self, name: str, primary: Primary, lag_ms: float):
        self.name, self.primary, self.lag_ms = name, primary, lag_ms
        self.data: dict[str, tuple[int, str]] = {}
        self.applied_lsn = 0

    def catch_up(self, now: float) -> None:
        log = self.primary.log
        while self.applied_lsn < len(log) and log[self.applied_lsn][1] + self.lag_ms <= now:
            lsn, _, key, value = log[self.applied_lsn]
            self.data[key] = (lsn, value)
            self.applied_lsn = lsn

    def get(self, key: str) -> tuple[int, str] | None:
        return self.data.get(key)


@dataclass
class Session:
    name: str
    last_write_lsn: int = 0
    last_read_lsn: int = 0    # the newest version this session has read
    seen: dict[str, int] = field(default_factory=dict)   # key -> newest version this session has seen


class Router:
    """Decides where each read goes. Writes always go to the primary."""

    def __init__(self, primary: Primary, replicas: list[Replica], rng: random.Random):
        self.primary, self.replicas, self.rng = primary, replicas, rng
        self.reads: Counter[str] = Counter()

    def write(self, session: Session, now: float, key: str, value: str) -> None:
        session.last_write_lsn = self.primary.write(now, key, value)

    def read(self, session: Session, key: str) -> tuple[int, str] | None:
        """Use a replica that has caught up to everything this session wrote or saw; else the primary."""
        needed = max(session.last_write_lsn, session.last_read_lsn)
        fresh = [r for r in self.replicas if r.applied_lsn >= needed]
        node = self.rng.choice(fresh) if fresh else self.primary
        self.reads[node.name] += 1
        got = node.get(key)
        if got is not None:
            session.last_read_lsn = max(session.last_read_lsn, got[0])   # never accept anything older later
        return got


def simulate(router_cls=Router, sessions: int = 40, steps: int = 400, seed: int = 15) -> dict:
    """Each step (10 ms): every session either updates its profile and reads it straight back,
    or reads a random other session's profile."""
    rng = random.Random(seed)
    primary = Primary()
    replicas = [Replica("replica-near", primary, 30), Replica("replica-far", primary, 400)]
    router = router_cls(primary, replicas, rng)
    users = [Session(f"user{i}") for i in range(sessions)]
    own_stale = monotonic = reads = 0
    for step in range(steps):
        now = step * 10.0
        for r in replicas:
            r.catch_up(now)
        for user in users:
            if rng.random() < 0.3:
                router.write(user, now, user.name, f"{user.name} v{step}")
                key, mine = user.name, user.last_write_lsn
            else:
                key, mine = rng.choice(users).name, 0
            got = router.read(user, key)
            reads += 1
            version = got[0] if got else 0
            if key == user.name and version < mine:
                own_stale += 1
            if version < user.seen.get(key, 0):
                monotonic += 1
            user.seen[key] = max(user.seen.get(key, 0), version)
    on_replicas = sum(n for name, n in router.reads.items() if name != "primary")
    return {"reads": reads, "stale_own_writes": own_stale, "went_back_in_time": monotonic,
            "replica_share": on_replicas / reads, "by_node": dict(router.reads)}


if __name__ == "__main__":
    print(simulate())
