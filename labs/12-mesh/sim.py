"""A small simulated internet for module 12. Provided: you do not need to change it.

It has just enough to show why connecting two devices is hard, and how Tailscale does it:
  * devices, some behind home routers that do NAT (network address translation)
  * two STUN servers that tell a device what address the internet sees it as
  * a coordination server (the control plane) that shares keys and addresses
  * relay servers (like Tailscale's DERP) that forward packets when nothing else works
Time is simulated in milliseconds; nothing touches your real network.
Latency comes from the distance between cities, at about 200 km per millisecond in fiber,
times 1.5 for real-world routes.
"""

from __future__ import annotations

import heapq
import itertools
import math
import random
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable

PORT = 41641          # the UDP port every device uses (Tailscale's default)
LAN_MS = 0.5          # one hop on a home network
TICK_MS = 25          # how often each node calls Traversal.on_tick()
SEND_EVERY_MS = 20    # the app sends one packet every 20 ms, like a voice call (50 a second)

CITIES = {
    "rochester": (43.16, -77.61), "new-york": (40.71, -74.01), "chicago": (41.88, -87.63),
    "london": (51.51, -0.13), "frankfurt": (50.11, 8.68), "toronto": (43.65, -79.38),
}

# kind of NAT -> (mapping, filtering). See the module 12 study guide.
#   eim: endpoint-independent mapping: one public port for everything this device sends ("easy")
#   edm: endpoint-dependent mapping: a new public port for every new destination ("hard")
#   apdf: only replies from the exact address and port you sent to get in
#   adf:  replies from any port at an address you sent to get in
#   eif:  anyone may send to an open mapping
NAT_KINDS = {"easy": ("eim", "apdf"), "hard": ("edm", "apdf"), "open": ("eim", "eif"), "loose": ("edm", "adf")}


@dataclass(frozen=True, order=True)
class Addr:
    ip: str
    port: int

    def __str__(self) -> str:
        return f"{self.ip}:{self.port}"


@dataclass
class Packet:
    src: Addr
    dst: Addr
    kind: str
    body: dict


def one_way_ms(a: str, b: str) -> float:
    if a == b:
        return 1.0
    (la1, lo1), (la2, lo2) = CITIES[a], CITIES[b]
    p1, p2, dl = math.radians(la1), math.radians(la2), math.radians(lo2 - lo1)
    km = 6371 * math.acos(min(1.0, math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)))
    return round(km / 200 * 1.5 + 1, 1)


class Internet:
    def __init__(self) -> None:
        self.now = 0.0
        self._events: list = []
        self._seq = itertools.count()
        self.hosts: dict[str, tuple[Callable[[Packet], None], str]] = {}
        self.dropped: Counter[str] = Counter()

    def at(self, delay: float, fn: Callable[[], None]) -> None:
        heapq.heappush(self._events, (self.now + delay, next(self._seq), fn))

    def attach(self, ip: str, city: str, receive: Callable[[Packet], None]) -> None:
        self.hosts[ip] = (receive, city)

    def send(self, pkt: Packet, from_city: str, extra_ms: float = 0.0) -> None:
        target = self.hosts.get(pkt.dst.ip)
        if target is None:  # private addresses such as 192.168.x.x do not exist on the internet
            self.dropped["no route to " + ("a private address" if pkt.dst.ip.startswith("192.168.") else pkt.dst.ip)] += 1
            return
        receive, city = target
        self.at(one_way_ms(from_city, city) + extra_ms, lambda: receive(pkt))

    def run(self, until: float) -> None:
        while self._events and self._events[0][0] <= until:
            when, _, fn = heapq.heappop(self._events)
            self.now = when
            fn()
        self.now = until


class Nat:
    """A home router. Rewrites addresses on the way out; decides what may come back in."""

    _subnets = itertools.count(1)

    def __init__(self, net: Internet, public_ip: str, city: str, kind: str, seed: int = 1):
        self.net, self.public_ip, self.city, self.kind = net, public_ip, city, kind
        self.mapping, self.filtering = NAT_KINDS[kind]
        self.subnet = next(Nat._subnets)
        self.lan: dict[str, Device] = {}
        self.out: dict[tuple, int] = {}                       # (inside addr, destination or None) -> public port
        self.table: dict[int, tuple[Addr, set[Addr]]] = {}    # public port -> (inside addr, who we sent to)
        self.rng = random.Random(seed)
        self.drops = 0
        net.attach(public_ip, city, self.inbound)

    def add(self, device: "Device") -> str:
        ip = f"192.168.{self.subnet}.{10 + len(self.lan)}"
        self.lan[ip] = device
        return ip

    def outbound(self, pkt: Packet) -> None:
        if pkt.dst.ip in self.lan:                            # same home network: no NAT needed
            target = self.lan[pkt.dst.ip]
            self.net.at(LAN_MS, lambda: target.deliver(pkt))
            return
        if pkt.dst.ip == self.public_ip:                      # "hairpinning": most routers do not support it
            self.drops += 1
            return
        key = (pkt.src, pkt.dst if self.mapping == "edm" else None)
        port = self.out.get(key)
        if port is None:
            port = self.rng.randrange(1024, 65536)
            while port in self.table:
                port = self.rng.randrange(1024, 65536)
            self.out[key] = port
            self.table[port] = (pkt.src, set())
        self.table[port][1].add(pkt.dst)
        self.net.send(Packet(Addr(self.public_ip, port), pkt.dst, pkt.kind, pkt.body), self.city)

    def inbound(self, pkt: Packet) -> None:
        entry = self.table.get(pkt.dst.port)
        if entry is None:
            self.drops += 1
            return
        inside, sent_to = entry
        if self.filtering == "apdf":
            allowed = pkt.src in sent_to
        elif self.filtering == "adf":
            allowed = any(a.ip == pkt.src.ip for a in sent_to)
        else:
            allowed = True
        if not allowed:
            self.drops += 1
            return
        device = self.lan.get(inside.ip)
        if device is not None:
            inner = Packet(pkt.src, inside, pkt.kind, pkt.body)
            self.net.at(LAN_MS, lambda: device.deliver(inner))


class Device:
    """A laptop, phone or server with one UDP socket on PORT."""

    def __init__(self, net: Internet, name: str, city: str, nat: Nat | None = None, public_ip: str | None = None):
        self.net, self.name, self.city, self.nat = net, name, city, nat
        self.receive: Callable[[Packet], None] = lambda pkt: None
        if nat is not None:
            self.ip = nat.add(self)
        else:
            self.ip = public_ip or f"198.51.100.{len(net.hosts) + 10}"
            net.attach(self.ip, city, self.deliver)

    @property
    def addr(self) -> Addr:
        return Addr(self.ip, PORT)

    def send(self, dst: Addr, kind: str, body: dict, extra_ms: float = 0.0) -> None:
        pkt = Packet(self.addr, dst, kind, body)
        if self.nat is not None:
            self.nat.outbound(pkt)
        else:
            self.net.send(pkt, self.city, extra_ms)

    def deliver(self, pkt: Packet) -> None:
        self.receive(pkt)

    def move_to(self, nat: Nat) -> None:
        """Roam to another network, as a laptop does when it leaves home for a cafe."""
        if self.nat is not None:
            self.nat.lan.pop(self.ip, None)
        self.nat = nat
        self.ip = nat.add(self)


class StunServer:
    def __init__(self, net: Internet, name: str, ip: str, city: str):
        self.dev = Device(net, name, city, public_ip=ip)
        self.dev.receive = self.on_packet

    def on_packet(self, pkt: Packet) -> None:
        if pkt.kind == "stun":
            self.dev.send(pkt.src, "stun-reply", {"txid": pkt.body["txid"], "observed": [pkt.src.ip, pkt.src.port]})


class Relay:
    """Like Tailscale's DERP: forwards packets by the recipient's key, through any NAT.

    Relays share a registry and forward to each other, so a packet goes
    sender -> sender's nearest relay -> recipient's nearest relay -> recipient.
    The relay only sees ciphertext in real life; here it never looks inside "inner".
    """

    def __init__(self, net: Internet, name: str, ip: str, city: str, registry: dict):
        self.dev = Device(net, name, city, public_ip=ip)
        self.dev.receive = self.on_packet
        self.city, self.registry = city, registry
        self.forwarded = 0

    def on_packet(self, pkt: Packet) -> None:
        if pkt.kind == "relay-hello":
            self.registry[pkt.body["from"]] = (self, pkt.src)
        elif pkt.kind == "relay-send":
            entry = self.registry.get(pkt.body["to"])
            if entry is None:
                return
            home, addr = entry
            extra = 0.0 if home is self else one_way_ms(self.city, home.city)
            self.forwarded += 1
            home.dev.send(addr, "relay-recv", {"from": pkt.body["from"], "inner": pkt.body["inner"]}, extra_ms=extra)


class Coordinator:
    """The control plane. Learns each node's key and addresses; tells every node about its peers.

    It is never in the data path. `visible(a, b)` decides whether node a may learn about node b
    (the module 12 challenge plugs access rules in here).
    """

    def __init__(self, net: Internet, ip: str, city: str, visible: Callable[[str, str], bool] | None = None):
        self.dev = Device(net, "coordinator", city, public_ip=ip)
        self.dev.receive = self.on_packet
        self.visible = visible or (lambda a, b: True)
        self.nodes: dict[str, dict] = {}
        self.up = True

    def on_packet(self, pkt: Packet) -> None:
        if not self.up or pkt.kind != "register":
            return
        self.nodes[pkt.body["from"]] = {"endpoints": pkt.body["endpoints"], "addr": pkt.src}
        for key, info in self.nodes.items():
            peers = {other: {"endpoints": o["endpoints"]} for other, o in self.nodes.items()
                     if other != key and self.visible(key, other)}
            self.dev.send(info["addr"], "netmap", {"peers": peers})


@dataclass
class Arrival:
    seq: int
    sent_ms: float
    arrived_ms: float
    via: str           # "relay", or the address it came from directly


class Node:
    """What tailscaled does on each device, minus the encryption. Uses your Traversal for every peer."""

    def __init__(self, net: Internet, key: str, device: Device, stuns: list[StunServer], coordinator: Coordinator,
                 relays: list[Relay], traversal_cls):
        self.net, self.key, self.device = net, key, device
        self.stuns, self.coordinator, self.traversal_cls = stuns, coordinator, traversal_cls
        self.home = min(relays, key=lambda r: one_way_ms(device.city, r.city))
        self.links: dict = {}
        self.observed: dict[str, Addr] = {}
        self.arrivals: dict[str, list[Arrival]] = {}
        self.sent: Counter[str] = Counter()
        self.no_path: Counter[str] = Counter()
        self.registered_epoch = -1
        self.epoch = 0
        self._txid = itertools.count()
        device.receive = self.on_packet

    # -- control plane -------------------------------------------------
    def start(self) -> None:
        self._discover()
        self.net.at(TICK_MS, self._tick)

    def _discover(self) -> None:
        self.epoch += 1
        self.observed = {}
        epoch = self.epoch
        for stun in self.stuns:
            self.device.send(stun.dev.addr, "stun", {"txid": f"{stun.dev.name}:{epoch}"})
        self.device.send(self.home.dev.addr, "relay-hello", {"from": self.key})
        self.net.at(500, lambda: self._register(epoch))     # register anyway if a STUN answer is lost

    def endpoints(self) -> list[Addr]:
        found = [self.device.addr]
        for addr in self.observed.values():
            if addr not in found:
                found.append(addr)
        return found

    def _register(self, epoch: int) -> None:
        if epoch != self.epoch or self.registered_epoch == epoch:
            return
        self.registered_epoch = epoch
        self.device.send(self.coordinator.dev.addr, "register",
                         {"from": self.key, "endpoints": [[a.ip, a.port] for a in self.endpoints()]})

    def move_to(self, nat: Nat) -> None:
        self.device.move_to(nat)
        self._discover()

    # -- packets ---------------------------------------------------------
    def on_packet(self, pkt: Packet) -> None:
        body = pkt.body
        if pkt.kind == "stun-reply":
            name, epoch = body["txid"].split(":")
            if int(epoch) == self.epoch:
                self.observed[name] = Addr(*body["observed"])
                if len(self.observed) == len(self.stuns):
                    self._register(self.epoch)
        elif pkt.kind == "netmap":
            for key, info in body["peers"].items():
                link = self.links.get(key)
                if link is None:
                    link = self.links[key] = self.traversal_cls(self.key, key, self._sender(key), lambda: self.net.now)
                link.on_endpoints([Addr(*e) for e in info["endpoints"]])
        elif pkt.kind in ("probe", "pong"):
            link = self.links.get(body.get("from"))
            if link is not None:
                (link.on_probe if pkt.kind == "probe" else link.on_pong)(pkt.src, body["txid"])
        elif pkt.kind == "data":
            self._arrive(body, str(pkt.src))
        elif pkt.kind == "relay-recv" and body["inner"].get("kind") == "data":
            self._arrive(body["inner"], "relay")

    def _sender(self, peer: str):
        def send(addr: Addr, kind: str, body: dict) -> None:
            self.device.send(addr, kind, {**body, "from": self.key})
        return send

    def _arrive(self, body: dict, via: str) -> None:
        self.arrivals.setdefault(body["from"], []).append(Arrival(body["seq"], body["sent"], self.net.now, via))

    def _tick(self) -> None:
        for link in list(self.links.values()):
            link.on_tick()
        self.net.at(TICK_MS, self._tick)

    # -- the application -----------------------------------------------------
    def send_data(self, peer: str, seq: int) -> None:
        self.sent[peer] += 1
        link = self.links.get(peer)
        route = link.route() if link is not None else None
        inner = {"kind": "data", "seq": seq, "from": self.key, "sent": self.net.now}
        if route is None:
            self.no_path[peer] += 1
        elif route == "relay":
            self.device.send(self.home.dev.addr, "relay-send", {"from": self.key, "to": peer, "inner": inner})
        else:
            self.device.send(route, "data", inner)


# ---------------------------------------------------------------- scenarios

@dataclass
class World:
    net: Internet
    nodes: dict[str, Node] = field(default_factory=dict)
    nats: dict[str, Nat] = field(default_factory=dict)
    coordinator: Coordinator | None = None
    relays: list[Relay] = field(default_factory=list)


def build_world(traversal_cls, visible=None) -> World:
    net = Internet()
    world = World(net)
    registry: dict = {}
    world.relays = [Relay(net, "relay-nyc", "203.0.113.10", "new-york", registry),
                    Relay(net, "relay-fra", "203.0.113.11", "frankfurt", registry)]
    stuns = [StunServer(net, "stun1", "203.0.113.20", "new-york"), StunServer(net, "stun2", "203.0.113.21", "chicago")]
    world.coordinator = Coordinator(net, "203.0.113.30", "toronto", visible)
    world._stuns = stuns  # type: ignore[attr-defined]
    world._traversal = traversal_cls  # type: ignore[attr-defined]
    return world


_public_ips = itertools.count(40)


def add_node(world: World, key: str, city: str, nat_kind: str | None, nat: Nat | None = None, seed: int = 1) -> Node:
    if nat is None and nat_kind not in (None, "none"):
        nat = Nat(world.net, f"100.64.0.{next(_public_ips)}", city, nat_kind, seed)
        world.nats[key] = nat
    device = Device(world.net, key, city, nat=nat, public_ip=None if nat else f"198.51.100.{next(_public_ips)}")
    node = Node(world.net, key, device, world._stuns, world.coordinator, world.relays, world._traversal)  # type: ignore[attr-defined]
    world.nodes[key] = node
    node.start()
    return node


def stream(world: World, a: str, b: str, start_ms: float = 0.0) -> None:
    """a and b send to each other every SEND_EVERY_MS, like both sides of a call."""
    counter = itertools.count()

    def tick() -> None:
        seq = next(counter)
        world.nodes[a].send_data(b, seq)
        world.nodes[b].send_data(a, seq)
        world.net.at(SEND_EVERY_MS, tick)

    world.net.at(start_ms, tick)


def direction_stats(world: World, sender: str, receiver: str, warmup_ms: float = 2000) -> dict:
    sent = world.nodes[sender].sent[receiver]
    arrivals = world.nodes[receiver].arrivals.get(sender, [])
    seqs = {a.seq for a in arrivals}
    end = world.net.now - 500  # packets sent in the last half second may still be in flight
    after = [s for s in range(sent) if warmup_ms <= s * SEND_EVERY_MS <= end]
    direct = [a for a in arrivals if a.via != "relay"]
    last = arrivals[-50:]
    latencies = sorted(a.arrived_ms - a.sent_ms for a in last)
    link = world.nodes[sender].links.get(receiver)
    route = link.route() if link is not None else None
    return {
        "sent": sent,
        "delivered": len(seqs),
        "delivered_after_warmup": sum(1 for s in after if s in seqs) / len(after) if after else 0.0,
        "first_ms": round(min((a.arrived_ms for a in arrivals), default=float("nan")), 1),
        "first_direct_ms": round(min((a.arrived_ms for a in direct), default=float("nan")), 1),
        "route": "none" if route is None else str(route),
        "latency_ms": round(latencies[len(latencies) // 2], 1) if latencies else None,
    }


PLACES = {"a": "rochester", "b": "london"}


def run_pair(traversal_cls, kind_a: str, kind_b: str, seconds: float = 10, same_lan: bool = False) -> dict:
    world = build_world(traversal_cls)
    if same_lan:
        home = Nat(world.net, "100.64.0.99", "rochester", "easy", seed=7)
        add_node(world, "a", "rochester", None, nat=home)
        add_node(world, "b", "rochester", None, nat=home)
    else:
        add_node(world, "a", PLACES["a"], kind_a, seed=11)
        add_node(world, "b", PLACES["b"], kind_b, seed=12)
    stream(world, "a", "b")
    world.net.run(seconds * 1000)
    return {"a->b": direction_stats(world, "a", "b"), "b->a": direction_stats(world, "b", "a"), "world": world}


def run_roaming(traversal_cls, seconds: float = 12, move_at_ms: float = 5000) -> dict:
    """a (easy NAT, home) talks to b (easy NAT, London); at move_at_ms a moves to a cafe network."""
    world = build_world(traversal_cls)
    add_node(world, "a", "rochester", "easy", seed=11)
    add_node(world, "b", "london", "easy", seed=12)
    cafe = Nat(world.net, "100.64.0.200", "rochester", "easy", seed=21)
    stream(world, "a", "b")
    world.net.at(move_at_ms, lambda: world.nodes["a"].move_to(cafe))
    world.net.run(seconds * 1000)
    out = {}
    for sender, receiver in (("a", "b"), ("b", "a")):
        arrivals = world.nodes[receiver].arrivals.get(sender, [])
        seqs = {x.seq for x in arrivals}
        window = range(int(move_at_ms // SEND_EVERY_MS), int((seconds * 1000 - 1000) // SEND_EVERY_MS))
        lost = sum(1 for s in window if s not in seqs)
        back = [x.arrived_ms for x in arrivals if x.via != "relay" and x.sent_ms > move_at_ms]
        out[f"{sender}->{receiver}"] = {"lost": lost, "direct_again_after_ms": round(min(back) - move_at_ms, 1) if back else None,
                                        "route": str(world.nodes[sender].links[receiver].route())}
    out["world"] = world
    return out


def run_outage(traversal_cls, seconds: float = 10, outage_at_ms: float = 3000, join_at_ms: float = 4000) -> dict:
    """a and b connect; the coordination server goes down; then c tries to join."""
    world = build_world(traversal_cls)
    add_node(world, "a", "rochester", "easy", seed=11)
    add_node(world, "b", "london", "easy", seed=12)
    stream(world, "a", "b")

    def outage() -> None:
        world.coordinator.up = False

    def join() -> None:
        add_node(world, "c", "chicago", "easy", seed=13)
        stream(world, "c", "a")

    world.net.at(outage_at_ms, outage)
    world.net.at(join_at_ms, join)
    world.net.run(seconds * 1000)
    after = lambda s, r, since: (  # noqa: E731
        sum(1 for x in world.nodes[r].arrivals.get(s, []) if x.sent_ms >= since),
        sum(1 for i in range(world.nodes[s].sent[r]) if i * SEND_EVERY_MS >= since - (join_at_ms if s == "c" or r == "c" else 0)))
    return {
        "a->b after outage": {"delivered": after("a", "b", outage_at_ms)[0], "route": str(world.nodes["a"].links["b"].route())},
        "c->a": {"delivered": len(world.nodes["a"].arrivals.get("c", [])), "knows_a": "a" in world.nodes["c"].links},
        "world": world,
    }
