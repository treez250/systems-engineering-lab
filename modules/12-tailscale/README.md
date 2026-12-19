# Module 12. Reaching any device: NAT traversal, relays and identity-based access

Inspired by Tailscale's public engineering writing, especially "How Tailscale works" and "How NAT traversal works".
Time: about 5 hours in all (study guide 50 min, lab 2 h 45 min, challenge 1 h, review 30 min). You build: relay-first connections that upgrade to a direct path through two NATs, and survive a laptop changing networks. Challenge: default-deny access rules that also decide who may even see whom.

![Relay first, then a direct path](diagram.svg)

## The problem, as a story

CallHub runs on your laptop at home. You want to check `/metrics` from your phone on cellular, and a teammate in London wants to run the load test against it.

You have three bad options:

- **Open a port on your home router.** Now the whole internet can reach CallHub, including `/debug/threads`, which module 7 said must never be public.
- **A traditional VPN.** Every packet travels to one central box and back, even between two people in the same city. Once someone is "inside", they can usually reach everything.
- **Give up**, and copy files around.

The real obstacle is that neither device has a public address. Both sit behind a home router doing NAT. Your router does not know your teammate exists, so it throws their packets away.

## How Tailscale approaches it

| Piece | What it does | Here, in the lab |
|---|---|---|
| Device keys | Each device has a key pair. The key is its identity, not its IP address | `Node.key` |
| Coordination server | The **control plane**: shares keys, addresses and access rules. Never carries your data | `Coordinator` |
| STUN | "What address do you see me as?" A device learns its public address and port | `StunServer` |
| Hole punching | Both devices send to each other at the same time, so each router opens a door for the other's packets | your `Traversal` |
| Relays (DERP) | Forward encrypted packets by key when no direct path works. Work through any NAT | `Relay` |
| WireGuard | Encrypts everything end to end, so a relay only ever sees ciphertext | not simulated |
| Access rules | Default deny; identity-based; a device only learns about peers it may reach | the challenge |

## Vocabulary

| Term | Plain meaning |
|---|---|
| NAT | Your router shares one public address among your devices by rewriting addresses and ports |
| Mapping | The public port the router picks for your outgoing packets |
| Easy NAT (endpoint-independent mapping) | One public port for everything a device sends. What STUN sees is what everyone sees |
| Hard NAT (endpoint-dependent mapping) | A new public port for every destination. What STUN sees is useless to your peer |
| Filtering | Which incoming packets the router lets back in. Usually: only replies from where you sent to |
| CGNAT | NAT run by your ISP, often on top of your own. Often hard |
| Server-reflexive address | Your address as a STUN server sees it |
| Peer-reflexive address | Your address as your peer sees it. With a hard NAT, the only one that works |
| Control plane / data plane | Who decides and coordinates / where the actual packets flow |
| Tailnet | Your private network of devices |

## Hole punching, packet by packet

Laptop A and phone B are both behind easy NATs. Each has asked STUN for its public address and told the coordination server.

1. A sends a ping to B's public address. A's router notes "A talked to B" and lets it out.
2. B's router has never heard of A, so it drops the ping. That is fine.
3. At the same moment, B sends a ping to A's public address. B's router now expects A.
4. A's router lets B's ping in, because A just sent to exactly that address.
5. A answers. B's router lets it in. Both now have a direct path.

Steps 1 and 3 must overlap. That is why both sides ping every candidate every 100 ms while searching.

## When it cannot work

If B's NAT is hard, B uses a different port to talk to A than the one STUN saw. A's pings go to the wrong port. B's ping arrives from a port A's router never saw, so a strict router drops it.

Tailscale's writing describes tricks for this case: the hard side opens many ports and the easy side guesses. The arithmetic is the birthday problem. If the hard side opens 256 of 65,535 ports and the easy side probes random ones, the chance of a hit after k probes is 1 - (1 - 256/65535)^k. That is about 98% after 1,024 probes, and over 99.9% after 2,048.

When even that fails, the relay carries the traffic. It is slower, but the call works. In this lab, the relay added about 14 ms each way between Rochester and London.

## Control plane and data plane

The coordination server only introduces devices and hands out rules. Once two devices have a direct path, they do not need it. Tailscale's docs say devices keep using established connections and cached policies when the coordination server is unavailable. New devices cannot join until it returns. You test both in the lab.

The same split is why Tailscale can be private: the relay forwards by key and sees only encrypted packets.

## Identity-based access

A perimeter VPN asks "are you inside?" Tailscale-style rules ask "who are you, and what may you reach?"

```json
{"action": "accept", "src": ["group:eng"], "dst": ["tag:callhub:8080,443"]}
```

- Default deny: nothing is allowed unless a rule says so.
- Servers are tagged. A tagged device acts as its tag, not as the person who set it up.
- The coordination server only tells a device about peers it may reach. You cannot attack what you cannot find.

## When to use it, and what it costs

- Use a mesh like this to reach your own machines, staging servers, databases and customer-site boxes without opening ports to the internet.
- Costs: you depend on a coordination service (Tailscale's, or a self-hosted one such as the open-source Headscale); relayed pairs are slower; rules need owners and review.
- Failure modes: an allow-everything policy left in place; relying on a direct path for latency when one side is behind a hard NAT; forgetting that a tagged server is no longer "yours" in the rules.

## On a voice platform

Voice has had this problem for 25 years. SIP phones behind NAT, RTP media that cannot get in. WebRTC's ICE is the standard version of the same ideas: gather candidates (local, STUN-observed, peer-reflexive), run connectivity checks from both sides, and fall back to a TURN relay. LiveKit and every softphone do this. And reaching a PBX or edge box at a customer site without opening a firewall port is exactly the mesh in this module.

## Read

- [How Tailscale works](https://tailscale.com/blog/how-tailscale-works), Tailscale blog, March 2020
- [How NAT traversal works](https://tailscale.com/blog/how-nat-traversal-works/), Tailscale blog, August 2020
- [DERP servers](https://tailscale.com/kb/1232/derp-servers), Tailscale docs
- [Device connectivity](https://tailscale.com/docs/reference/device-connectivity), Tailscale docs (what `tailscale netcheck` tells you)

## Files you will touch

- `labs/12-mesh/traversal.py`: the `Traversal` class, the whole guided lab
- `labs/12-mesh/acl.py`: the challenge
- `labs/12-mesh/sim.py` is the simulated internet. Read it; you do not need to change it.

Next: [the lab](lab.md).
