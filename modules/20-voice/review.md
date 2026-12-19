# Module 20 review (25 min)

## Cheat sheet

- SIP sets the call up; SDP describes the media; RTP carries it over UDP; RTCP reports on it.
- 20 ms per packet, 50 packets a second. G.711: 80 kbps each way on the wire. Opus at 24 kbps: about 40.
- Mouth-to-ear under 150 ms feels natural; over 300 ms, people talk over each other.
- A jitter buffer trades delay for completeness. No fixed value is right everywhere: adapt.
- Late audio is lost audio. Conceal missing frames; never stall the speaker.
- One-way audio is usually NAT or a wrong address in SDP.
- WebRTC: ICE, DTLS-SRTP and Opus built in. SIP: interoperability with phone networks.
- Azure Communication Services: calling SDKs, numbers and Direct Routing without your own media servers.

## Flashcards

<details><summary>Why does voice use UDP, not TCP?</summary>

TCP retransmits lost data and delivers it in order, so one lost packet holds up everything after it. For live audio, a late packet is useless; better to skip it and conceal the gap.

</details>

<details><summary>What does a jitter buffer trade?</summary>

Delay for completeness. A longer buffer catches more late packets but makes the call feel slower.

</details>

<details><summary>What are SIP and SDP each for?</summary>

SIP is the signalling (invite, ring, answer, hang up). SDP, carried inside SIP, describes the media: addresses, ports and codecs.

</details>

<details><summary>What is packet loss concealment?</summary>

Filling a missing audio frame with a guess (repeat, stretch or fade the last one) instead of silence, so a lost packet is hard to hear.

</details>

<details><summary>Why is "jitter" in RTCP not the buffer delay to use?</summary>

It is a smoothed average of delay changes between consecutive packets. The buffer has to cover the rare large delays (spikes), which are far bigger than the average.

</details>

## Interview questions

**1. A customer says calls are choppy. How do you investigate?**
Separate network from endpoint. Look at RTCP or WebRTC stats for jitter, loss, and concealed samples, on both legs. Check Wi-Fi vs wired, codec, CPU, and whether the media path goes through a relay. Reproduce with a known-good network.

**2. How would you design a system that handles 10,000 concurrent calls?**
Separate signalling (stateless-ish, scales like an API) from media (CPU-bound, sticky per call). Scale media servers horizontally, place them near users, avoid transcoding, drain them for deploys instead of killing calls, and monitor quality per call (jitter, loss, MOS).

**3. What happens to calls during a deploy?**
Signalling can roll like any service. Media servers must stop taking new calls and keep existing ones until they end (module 19), or hand them off, which few protocols support well.

## Explain it without notes

Draw packets leaving every 20 ms, arriving unevenly, and the buffer turning them back into steady frames. Mark one late packet and one lost one, and say what the listener hears for each.

## Write a decision record

`docs/architecture/adr-2001-voice-media.md`: SIP, WebRTC or Azure Communication Services for CallHub's calls; the codec; the jitter buffer policy; and what you monitor per call.

## Portfolio write-up

```markdown
## A jitter buffer, measured

**Problem.** Calls sounded fine on a LAN and choppy on Wi-Fi and mobile.
**Approach.** (fixed jitter buffers, RFC 3550 jitter, an adaptive buffer, scored with the E-model)
**Evidence.** (best delay per network: 40, 80, 120, 200 ms; adaptive within 0.4 MOS of the best on each, 40 ms on the LAN)
**Tradeoffs.** (delay vs completeness; adapting audibly)
**Next improvement.** (for example: time-stretching instead of repeating frames, or reading live WebRTC stats)
```
