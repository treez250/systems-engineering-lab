# Module 12 reference solution

Spoilers. See it with `./lab solution 12`.

## traversal.py

```text
on_endpoints  remember the peer exists; add candidates; if anything is new, search fast for 5 s
on_tick       direct and silent for 1.5 s  -> forget it, search again
              direct                       -> keepalive ping every 500 ms
              no direct                    -> ping every candidate every 100 ms (2 s after the first 5 s)
on_probe      pong to src; if src is new, add it and ping it right back
on_pong       record round trip for the address pinged; direct = lowest round trip among live ones
route         direct, else "relay" once the peer is known, else None
```

Two details carry most of the weight:

- **Pong to the source, not to a known endpoint.** With a hard NAT, the ping arrives from a port no STUN server reported. Answering there, and adding it as a candidate, is what makes none <-> hard work.
- **Ping straight back on a new source.** It halves the time to a direct path, because you do not wait for your next 100 ms round.

## Measured (simulated time)

| Pair | Path | First packet | First direct packet | One-way |
|---|---|---|---|---|
| none <-> none | direct | 217 ms | 283 ms | 43.3 ms |
| easy <-> easy | direct | 218 ms | 384 ms | 43.8 ms |
| easy <-> hard | relay | 218 ms | none | 57.8 ms |
| hard <-> hard | relay | 218 ms | none | 57.8 ms |
| same home network | direct (LAN) | 28 ms | 40 ms | 0.5 ms |

Roaming: 63 and 65 packets lost (1.3 s of audio each way), direct again after 1.3 and 1.4 s. Outage: the existing call delivered 348 packets after the coordinator went down; c never learned about a.

## The questions

1. In `Nat.inbound`, with `apdf` filtering a packet is allowed only if it comes from an exact address the device sent to. A public device has no NAT at all, so the hard side's ping arrives and gets answered at its real port. Between easy and hard, the easy side has only sent to the hard side's STUN-observed ports, so the hard side's ping from a fresh port is refused.
2. About 150 ms one way is the usual comfort limit for conversation (ITU-T G.114). Adding 14 ms matters when a call is already close to that, for example with live translation in the path; it does not matter for a short local call.
3. `DEAD_MS`: a smaller value notices a dead path sooner, but a few lost pings on a lossy network would then flap you to the relay. Faster keepalives detect it sooner too, at the cost of more packets and battery.
4. The direct path and the relay never involve the coordinator. A new node can only learn its peers' keys and addresses from the coordinator.
5. A permissive (`eif`) router accepts packets from anyone at an open mapping, so even a hard peer's fresh port gets through: `hard <-> open` goes direct.

## Challenge: acl.py

`matches` handles `*`, tags, then refuses tagged nodes for user and group targets, then groups and users. `port_allowed` walks a comma list of `*`, single ports and ranges. `allowed` needs one accept rule whose src matches the source and whose dst entry (split at the last colon) matches the destination and port. `can_see` is "either may reach the other on some port".

"Cannot connect" is enforced by each device's packet filter. "Does not know it exists" is enforced by the coordinator. The second shrinks what an attacker on bob's laptop can even discover, and keeps the network map small.

## Alternatives

- **Port guessing** for easy <-> hard: the birthday-problem trick in the study guide.
- **Port mapping protocols** (UPnP, NAT-PMP, PCP): ask the router to open a port directly, when it supports them.
- **ICE / TURN** in WebRTC: the standardized version, with TURN as the relay.
- **IPv6**: when both sides have global IPv6 addresses, no NAT is involved, though firewalls still filter.
