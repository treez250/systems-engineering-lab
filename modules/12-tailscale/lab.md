# Module 12 lab: connect two devices that cannot see each other

Everything runs in a simulated internet, in a fraction of a second. Nothing touches your real network.

**Time: about 5 hours in all.** Study guide 50 min, lab 2 h 45 min, challenge 1 h, review 30 min. Each stage below shows its own time.

**Warm-up first:** about 4 h 18 min. Rebuild modules 0 to 11 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-12-tailscale
```

## Stage 1. Run the baseline (15 min)

```bash
python3 labs/12-mesh/simulate.py
```

On the starter:

```text
NATs                  path        delivered    first ms   direct ms  one-way ms
none <-> none         direct         100.0%         203         203        43.3
none <-> easy         FAILS            0.0%           -           -           -
none <-> hard         FAILS            0.0%           -           -           -
easy <-> easy         FAILS            0.0%           -           -           -
easy <-> hard         FAILS            0.0%           -           -           -
hard <-> hard         FAILS            0.0%           -           -           -
same home network     direct         100.0%          20          20         0.5
```

"none" means a public address, like a cloud server. Only two public machines, or two devices on the same home network, can talk. Every device behind a home router is unreachable.

- [ ] I can say why "same home network" works on the starter

## Stage 2. Trigger the problem, and predict (20 min)

Look at where the packets go:

```python
import sys; sys.path.insert(0, "labs/12-mesh")
import sim, traversal
r = sim.run_pair(traversal.Traversal, "easy", "easy")
print(r["a->b"]["route"])                       # where a sends its data
print(dict(r["world"].net.dropped))              # packets the internet could not deliver
print({k: n.drops for k, n in r["world"].nats.items()})   # packets each router refused
```

The starter sends to the peer's first address: its address inside its own home network (192.168.x.x). That address means nothing on the internet.

Now read `labs/12-mesh/sim.py`, class `Nat`. Then, before writing any code, fill in this table on paper: which pairs **can** get a direct path, and which can only use a relay?

| | none | easy | hard |
|---|---|---|---|
| none | | | |
| easy | | | |
| hard | | | |

Hint: with a hard NAT, the port that STUN saw is not the port your peer will see.

```bash
./lab check 12
```

- [ ] My prediction table is written down, with one sentence of reasoning per cell

## Stage 3. Implement the traversal (1 h 30 min)

Open `labs/12-mesh/traversal.py`. The six rules are in the docstring. Build them in order, running `python3 labs/12-mesh/simulate.py` after each:

1. **Relay first.** `route()` returns `"relay"` once you know the peer, and `None` before. Every row should now say `relay` and deliver 100%.
2. **Ping every candidate.** Keep a set of candidates. In `on_tick`, every 100 ms for 5 s after new endpoints arrive, send `"probe"` with a fresh `txid` to each, and remember when you sent it.
3. **Answer pings.** In `on_probe`, send a `"pong"` with the same txid to `src`, and add `src` to your candidates. If you have no direct path yet, ping `src` straight back.
4. **Switch on a pong.** In `on_pong`, look up the txid, record the round trip for that address, and pick the live address with the lowest one.
5. **Keepalive and fallback.** With a direct path, ping only it, every 500 ms. If it has not answered for 1.5 s, forget it, go back to the relay, and search again.
6. **Slow retries.** After the 5-second search, keep pinging every 2 s.

Run `./lab check 12` as you go. `test_same_home_network_uses_the_lan` passes only if you choose by round trip.

Stuck for more than 30 minutes? `./lab solution 12` shows the reference as a diff.

- [ ] `test_traversal.py` passes

## Stage 4. Measure and explain (30 min)

```bash
python3 labs/12-mesh/simulate.py
python3 labs/12-mesh/simulate.py --scenario roaming
python3 labs/12-mesh/simulate.py --scenario outage
```

With the reference solution:

```text
NATs                  path        delivered    first ms   direct ms  one-way ms
none <-> none         direct         100.0%         217         283        43.3
none <-> easy         direct         100.0%         218         384        43.8
none <-> hard         direct         100.0%         218         384        43.8
easy <-> easy         direct         100.0%         218         384        43.8
easy <-> hard         relay          100.0%         218           -        57.8
hard <-> hard         relay          100.0%         218           -        57.8
same home network     direct         100.0%          28          40         0.5
```

```text
a (Rochester) moves from home to a cafe network at 5.0 s, mid-call with b (London).
  a->b: 63 packets lost (1.3 s of audio); direct again: 1.3 s later
  b->a: 65 packets lost (1.3 s of audio); direct again: 1.4 s later
```

```text
a and b connect; the coordination server goes down at 3.0 s; c tries to join at 4.0 s.
  a->b after the outage: 348 packets delivered, route 100.64.0.41:32125
  c->a: 0 packets delivered; c learned about a: False
```

Compare with your stage 2 predictions. Then answer in `results/12-tailscale.md`:

1. Why does none <-> hard go direct, but easy <-> hard does not? Point at the line in `Nat.inbound` that decides it.
2. The relay costs 14 ms each way here. When would that matter for a voice call, and when not?
3. Roaming lost 1.3 s of audio. Which constant would you change to lose less, and what does that cost?
4. Why does the existing call survive the coordinator outage, while c cannot join?
5. Try `--pair easy open` and `--pair hard open`. What does a permissive router change?

**What this does not prove:**

- Anything about real routers. Real NATs time out mappings (often within 30 seconds to a few minutes for UDP), some allow hairpinning, some support port-mapping protocols (UPnP, NAT-PMP, PCP), and IPv6 may avoid NAT entirely.
- Security. The simulation does not encrypt or sign anything. In Tailscale, every ping and data packet is authenticated with the devices' keys, so nobody can fake a pong.
- How often each NAT type occurs in the real world. Measure your own (below).

- [ ] Results file written, with my predictions next to what really happened

### Optional: the real thing (about 30 minutes)

This step installs software and creates a Tailscale account, so it is your call. Install Tailscale on your laptop and phone, sign in to both, then:

```bash
tailscale netcheck
```

Look at `MappingVariesByDestIP`. `false` means your NAT is easy in this lab's sense; `true` means hard. (It measures mapping only, not filtering.)

```bash
tailscale ping <your phone's name>
```

It reports whether each answer came through a DERP relay or directly. Run it with the phone on Wi-Fi, then on cellular, and compare with your simulation.

To reach CallHub from your phone without exposing it to the internet, use `tailscale serve` to share local port 8080 inside your tailnet only. Its syntax has changed between versions; read `tailscale serve --help` first. Do not use Funnel for CallHub: Funnel publishes to the whole internet.

## Stage 5. Save it to Git (10 min)

```bash
./lab check 12
git status
git add -A
git status
git commit -m "Module 12: NAT traversal with relay fallback"
git push -u origin module-12-tailscale
gh pr create --fill --base main
```

The second `git status` should list your work (labs/12-mesh/traversal.py, results/12-tailscale.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: who may talk to whom (1 h)

Less help. Tests: `tests/module12/test_acl_challenge.py`. The rules are in `labs/12-mesh/acl.py`.

Implement `matches`, `port_allowed`, `allowed` and `can_see`:

- default deny
- users, groups, tags and `*` as targets
- ports as `*`, single ports, ranges and comma lists
- tagged devices act as their tags, never as their owner
- `can_see(a, b)` if either may reach the other on any port

The last test plugs your `can_see` into the coordinator: bob must never receive the database's addresses.

Then write: what is the difference between "bob cannot connect to db" and "bob does not know db exists"? Why do both matter?

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 12
git add -A
git status
git commit -m "Module 12 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
