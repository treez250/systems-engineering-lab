"""How one node reaches one peer: relay first, then a direct path through both NATs.

REFERENCE SOLUTION for module 12. Explanation: modules/12-tailscale/solution.md
"""

from __future__ import annotations

import itertools
from typing import Callable

from sim import Addr

FAST_PROBE_MS = 100     # ping every candidate this often while searching
FAST_WINDOW_MS = 5000   # for this long after new addresses arrive
SLOW_PROBE_MS = 2000    # then this often, in case something changes
KEEPALIVE_MS = 500      # ping the direct path this often once we have one
DEAD_MS = 1500          # no pong for this long: the direct path is gone


class Traversal:
    def __init__(self, my_key: str, peer_key: str, send: Callable[[Addr, str, dict], None], now: Callable[[], float]):
        self.my_key, self.peer_key, self.send, self.now = my_key, peer_key, send, now
        self.known = False                     # has the coordination server told us about this peer?
        self.candidates: set[Addr] = set()
        self.pending: dict[str, tuple[Addr, float]] = {}   # txid -> (address pinged, when)
        self.last_pong: dict[Addr, float] = {}
        self.rtt: dict[Addr, float] = {}
        self.direct: Addr | None = None
        self.last_probe = float("-inf")
        self.search_until = 0.0
        self._ids = itertools.count()

    def on_endpoints(self, endpoints: list[Addr]) -> None:
        self.known = True
        new = set(endpoints) - self.candidates
        self.candidates |= set(endpoints)
        if new or self.direct is None:
            self.search_until = self.now() + FAST_WINDOW_MS
            self.last_probe = float("-inf")   # start now, while the peer is starting too

    def _ping(self, addr: Addr) -> None:
        txid = f"{self.my_key}-{next(self._ids)}"
        self.pending[txid] = (addr, self.now())
        self.send(addr, "probe", {"txid": txid})

    def on_tick(self) -> None:
        if not self.known:
            return
        now = self.now()
        if self.direct is not None and now - self.last_pong.get(self.direct, float("-inf")) > DEAD_MS:
            self.direct = None                         # it stopped answering: fall back to the relay
            self.search_until = now + FAST_WINDOW_MS
        if self.direct is not None:
            if now - self.last_probe >= KEEPALIVE_MS:
                self.last_probe = now
                self._ping(self.direct)
            return
        interval = FAST_PROBE_MS if now < self.search_until else SLOW_PROBE_MS
        if now - self.last_probe >= interval:
            self.last_probe = now
            for addr in sorted(self.candidates):
                self._ping(addr)

    def on_probe(self, src: Addr, txid: str) -> None:
        self.send(src, "pong", {"txid": txid})
        if src not in self.candidates:                 # a port no STUN server could have told us
            self.candidates.add(src)
            if self.direct is None:
                self._ping(src)

    def on_pong(self, src: Addr, txid: str) -> None:
        sent = self.pending.pop(txid, None)
        if sent is None:
            return
        addr, at = sent
        now = self.now()
        self.last_pong[addr] = now
        self.rtt[addr] = now - at
        alive = [a for a in self.rtt if now - self.last_pong[a] <= DEAD_MS]
        self.direct = min(alive, key=lambda a: (self.rtt[a], a))

    def route(self) -> Addr | str | None:
        if self.direct is not None:
            return self.direct
        return "relay" if self.known else None
