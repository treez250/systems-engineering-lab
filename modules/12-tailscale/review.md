# Module 12 review (30 min)

## Cheat sheet

- NAT hides devices; a router drops packets it was not expecting.
- STUN tells you your public address and port as one server sees it. Ask two servers: different ports mean a hard NAT.
- Hole punching: both sides ping every candidate at the same time. Each outgoing ping opens your own router for the reply.
- Answer pings to the address they came from, and remember it: the peer-reflexive address is the one that works through a hard NAT.
- Start on the relay, upgrade to direct, keep the direct path alive, fall back when it dies.
- Easy + easy, and anything + public, go direct. Hard + hard needs a relay (or port-guessing tricks).
- The control plane introduces devices; the data plane carries packets. An outage of the first does not break the second.
- Default deny, identity-based rules, tagged servers, and a device only learns about peers it may reach.
- WebRTC's ICE, STUN and TURN are the same ideas, standardized.

## Flashcards

<details><summary>What does a NAT's mapping decide, and what does its filtering decide?</summary>

Mapping: which public port your outgoing packets use. Filtering: which incoming packets are allowed back in.

</details>

<details><summary>What makes a NAT "hard"?</summary>

It picks a new public port for every destination, so the port STUN saw is not the port your peer will see.

</details>

<details><summary>Why must both sides ping at the same time?</summary>

Each side's outgoing ping is what tells its own router to accept the other side's ping. If only one side sends, the other router drops it.

</details>

<details><summary>What is a peer-reflexive address?</summary>

Your address as your peer sees it, learned from where their pings arrived from. Through a hard NAT it is the only one that works.

</details>

<details><summary>Why start on the relay instead of waiting for a direct path?</summary>

The first packets get through immediately. In the lab: relay at about 218 ms, direct at about 384 ms. Nobody waits for the search.

</details>

<details><summary>What happens to existing connections when the coordination server goes down?</summary>

They keep working: the data path never goes through it. New devices cannot join until it is back.

</details>

<details><summary>How does a relay forward packets it cannot read?</summary>

By the recipient's key. The payload is encrypted end to end, so the relay only sees ciphertext.

</details>

<details><summary>Why does a tagged server not count as its owner in the rules?</summary>

So access follows what the machine is for, not who clicked "add device". Otherwise a server would inherit everything its admin may reach.

</details>

## Interview questions

**1. How do two devices behind NAT connect directly?**
Each learns its public address from STUN and shares candidates through a signaling or coordination server. Both send connectivity checks to every candidate at the same time, which opens each NAT for the other. They answer checks at the address the check came from, and use the first pair that works, preferring the lowest round trip. If nothing works, they use a relay.

**2. What is the difference between a perimeter VPN and a mesh like Tailscale?**
A perimeter VPN routes everything through a central gateway and trusts whoever is inside. A mesh connects devices directly, encrypts end to end, and checks identity-based rules per connection, so being on the network does not mean reaching everything.

**3. Explain control plane and data plane with an example.**
The control plane decides and coordinates: Tailscale's coordination server distributes keys and rules. The data plane moves the actual packets: device to device, or through a relay. Separating them means a control-plane outage stops changes, not traffic.

**4. How would this apply to a voice product?**
Media between endpoints behind NAT uses ICE: gather host, STUN and relay candidates, check connectivity from both sides, fall back to TURN. Plan for the relayed share of calls in capacity and latency budgets.

## Explain it without notes

Draw two houses, two routers, a STUN server and a relay. Number the five packets of a successful hole punch. Then show where it breaks with a hard NAT.

## Write a decision record

`docs/architecture/adr-1201-reaching-devices.md`: how you would give a teammate, your phone and a monitoring box access to CallHub. Port forwarding, a VPN gateway or a mesh, and which rules.

## Portfolio write-up

```markdown
## NAT traversal with relay fallback, in a simulated internet

**Problem.** Devices behind home routers could not reach each other at all.
**Approach.** (relay first; simultaneous pings to every candidate; peer-reflexive addresses; keepalive and fallback; default-deny rules)
**Evidence.** (the matrix before and after; roaming loss; behavior during a control plane outage)
**Tradeoffs.** (keepalive traffic vs. failover speed; relayed pairs are slower)
**Next improvement.** (for example: port guessing for easy + hard pairs)
```
