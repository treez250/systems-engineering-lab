# Module 20 lab: a jitter buffer, measured

**Time: about 5 hours in all.** Study guide 1 h, lab 2 h 30 min, challenge 1 h 15 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 7 h 43 min. Rebuild modules 0 to 19 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-20-voice
```

## Stage 1. Run the baseline (20 min)

```bash
python3 labs/20-voice/experiment.py
```

The starter has no jitter buffer, so every network prints `not written yet`. The last line already works:

```text
Bandwidth per direction, on the wire: G.711 80.0 kbps; Opus at 24 kbps 40.0 kbps (20 ms packets).
```

Read `labs/20-voice/network.py`. Four networks are simulated for 60 seconds each: an office LAN, home broadband, busy Wi-Fi (with loss in bursts and delay spikes) and mobile 4G. `mos()` turns delay and missing audio into a score.

- [ ] I know what each network profile does, and why 20 ms of audio means 50 packets a second

## Stage 2. Plan the buffer (25 min)

Read `labs/20-voice/jitter.py`. Write down, for a buffer with `delay_ms = 80`:

- when packet 10 (sent at 200 ms) is played
- what happens if it arrives at 270 ms, at 290 ms, and never
- what the speaker gets in each case

```bash
./lab check 20
```

- [ ] My answers are written down, and I know which tests are for the challenge

## Stage 3. Build it (1 h)

**`JitterBuffer`:** keep frames in a dict by `seq`, and a set of `seq` numbers already seen. In `push`, ignore duplicates; if `arrival_ms > packet.sent_ms + delay_ms`, count it as late and drop it; otherwise store it. In `play`, work out `seq = (now_ms - delay_ms) // 20`; pop it and return `("audio", seq)`, or return `("concealed", seq)`. Count both in `stats`.

**`interarrival_jitter`:** walk consecutive arrivals; `D = (arrival_j - arrival_i) - (sent_j - sent_i)`; `J += (abs(D) - J) / 16`. That is RFC 3550's formula, with times in milliseconds instead of RTP timestamp units.

Stuck for more than 30 minutes? `./lab solution 20` shows the reference as a diff.

- [ ] `JitterBufferTest` and `InterarrivalJitterTest` pass

## Stage 4. Measure and explain (35 min)

```bash
python3 labs/20-voice/experiment.py
```

With the reference solution (fixed buffers only):

```text
network                 buffer  audio missing  late pkts  mouth-to-ear ms   MOS
office LAN         fixed 40 ms          0.0%          0               60  4.40  <- best
home broadband     fixed 40 ms         16.5%        491               60  2.86
home broadband     fixed 80 ms          0.2%          4              100  4.36  <- best
busy Wi-Fi         fixed 80 ms          7.2%        156              100  3.59
busy Wi-Fi        fixed 120 ms          3.5%         46              140  3.95  <- best
mobile 4G         fixed 120 ms         16.7%        416              140  2.75
mobile 4G         fixed 200 ms          4.6%         55              220  3.52  <- best
```

(Some rows left out. RFC 3550 jitter: 0.9 ms on the LAN, 11.3 on broadband, 17.5 on Wi-Fi, 36.9 on 4G.)

Answer in `results/20-voice.md`:

1. Every network has a different best delay. What would you set for a product used on all four, and what does that cost on the office LAN?
2. On busy Wi-Fi, even 200 ms leaves 2.1% of audio missing. Where does it go? (Hint: `late pkts` is only 3.)
3. RFC 3550 jitter on 4G is 36.9 ms, yet the buffer needs about 200 ms. Why is "jitter" not the delay to set?

**What this does not prove:**

- That a MOS number is what a person hears. The E-model estimates it; real tests use recordings and listeners (or POLQA).
- Anything about echo, codecs' own delay, noise or volume. This module covers timing only.

- [ ] Results file written

### Optional: a real WebRTC call in your browser (about 20 minutes, free)

Open `chrome://webrtc-internals` (or `about:webrtc` in Firefox) in one tab, and any WebRTC call in another (a video meeting works). Find the inbound audio stream and watch `jitter`, `packetsLost`, `jitterBufferDelay` and `concealedSamples`. Those are the numbers you just computed, measured live.

### Optional: on Azure (about 30 minutes, small cost)

Azure Communication Services gives you calling without running media servers. Create one, then follow Microsoft's "Add voice calling to your app" quickstart for the browser:

```bash
az login
az group create --name rg-lab20 --location eastus2
az communication create --name <uniquename> --resource-group rg-lab20 --location global --data-location UnitedStates
```

Delete it when you are done: `az group delete --name rg-lab20 --yes --no-wait`. Buying a phone number has a monthly cost and is not needed for browser-to-browser calls.

## Stage 5. Save it to Git (10 min)

```bash
./lab check 20
git status
git add -A
git status
git commit -m "Module 20: a jitter buffer"
git push -u origin module-20-voice
gh pr create --fill --base main
```

The second `git status` should list your work (labs/20-voice/jitter.py, results/20-voice.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: an adaptive jitter buffer (1 h 15 min)

Write `AdaptiveJitterBuffer` in the same file. It must not be told the network. Watch transit times (`arrival_ms - sent_ms`) as packets arrive, pick a delay that covers nearly all of them, and change it carefully: one frame at a time, growing faster than it shrinks. `current_delay_ms` is read by the experiment.

The check runs all four networks: your buffer must score within 0.4 MOS of the best fixed buffer on each, and keep the office LAN at 60 ms or less.

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 20
git add -A
git status
git commit -m "Module 20 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
