"""How one node reaches one peer: relay first, then a direct path through both NATs.

MODULE 12 (Tailscale: NAT traversal) - you write this class. Tests: ./lab check 12

The node calls you like this:
  on_endpoints(addrs)    the coordination server says the peer may be reachable at these addresses
                         (its own address, then what each STUN server saw)
  on_tick()              every 25 ms of simulated time
  on_probe(src, txid)    the peer pinged you directly; src is the address the packet came from
  on_pong(src, txid)     the peer answered one of your pings
  route()                where to send the next data packet: an Addr (direct), "relay", or None (drop it)

You can call:
  self.send(addr, "probe", {"txid": "..."})    ping an address directly
  self.send(addr, "pong", {"txid": "..."})     answer a ping
  self.now()                                   simulated time in ms

Target behavior (the tests check each rule):
  1. Never leave the caller waiting: use the relay as soon as you know the peer exists.
  2. Ping every candidate address, every 100 ms, for the first 5 s. Both sides do this at the same time,
     so each side's outgoing ping opens its own NAT for the other side's ping.
  3. Answer every ping with a pong to the address it came from, and add that address to your candidates.
     With a "hard" NAT, that is the only way to learn the port the peer really uses.
  4. A pong proves a direct path. Switch to it. If several work, use the one with the lowest round trip.
  5. Keep the direct path alive with a ping every 500 ms. If it has not answered for 1.5 s, go back to the
     relay and start pinging every candidate again. (Laptops change networks.)
  6. After the first 5 s with no direct path, keep trying every 2 s, in case something changes.

STARTER VERSION: sends straight to the first address it was given. That is the peer's address inside
its own home network, so it only works when both devices are on the same network.
"""

from __future__ import annotations

from typing import Callable

from sim import Addr


class Traversal:
    def __init__(self, my_key: str, peer_key: str, send: Callable[[Addr, str, dict], None], now: Callable[[], float]):
        self.my_key = my_key
        self.peer_key = peer_key
        self.send = send
        self.now = now
        self.endpoints: list[Addr] = []

    def on_endpoints(self, endpoints: list[Addr]) -> None:
        self.endpoints = list(endpoints)

    def on_tick(self) -> None:
        pass

    def on_probe(self, src: Addr, txid: str) -> None:
        pass

    def on_pong(self, src: Addr, txid: str) -> None:
        pass

    def route(self) -> Addr | str | None:
        return self.endpoints[0] if self.endpoints else None
