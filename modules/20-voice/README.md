# Module 20. Real-time voice: SIP, RTP, jitter and codecs

Inspired by RFC 3261 (SIP), RFC 3550 (RTP), the ITU-T G.107 E-model, and how WebRTC handles audio.
Time: about 5 hours in all (study guide 1 h, lab 2 h 20 min, challenge 1 h 15 min, review 25 min). You build: a jitter buffer that plays 20 ms audio frames on time from an uneven network, and RFC 3550's jitter estimate. Challenge: an adaptive jitter buffer that picks its own delay.

![Packets in, steady frames out](diagram.svg)

## The problem, as a story

Every other module in this lab is about requests that can wait a few hundred milliseconds, or retry. A phone call cannot do either. Audio that arrives late is useless, and a retry arrives later still.

CallHub's calls sound fine in the office and choppy on a customer's phone at home. Nothing is "down". The network delivers 98% of packets, just not evenly. This module is about turning an uneven stream into steady sound, and measuring how good it sounds.

## How a call is set up and carried

| Layer | What it does | Standard |
|---|---|---|
| Signalling | Sets the call up and tears it down: who, where, which codecs | SIP (RFC 3261), or WebRTC's own signalling over WebSocket |
| Session description | The offer and answer: addresses, ports, codecs | SDP (RFC 8866), offer/answer (RFC 3264) |
| Media | The audio itself, in small packets over UDP | RTP (RFC 3550), with RTCP reports beside it |
| Security | Encrypts media; protects signalling | SRTP (RFC 3711), DTLS-SRTP in WebRTC, TLS for SIP |
| NAT traversal | Gets UDP through home routers | STUN, TURN, ICE (module 12) |

A SIP call, simplified:

```text
Caller                    Proxy                    Callee
  | INVITE (SDP offer) ---> | INVITE --------------> |
  | <--------- 100 Trying   | <---------- 180 Ringing|
  | <---------- 180 Ringing |                        |
  | <------ 200 OK (SDP answer) <------------ 200 OK |
  | ACK ------------------------------------------>  |
  | <============ RTP audio, both directions ======> |
  | BYE ------------------------------------------>  |
  | <-------------------------------------- 200 OK   |
```

Signalling and media take different paths. Media usually goes straight between the endpoints, or through a media server, not through the proxy.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Codec | How audio is compressed: G.711 (64 kbps, no compression), Opus (6 to 510 kbps, adaptive), G.722 (wideband) |
| Packetization time (ptime) | Audio per packet, usually 20 ms, so 50 packets a second |
| Latency | Mouth-to-ear delay. Under 150 ms one way feels natural; over 300 ms people talk over each other |
| Jitter | Variation in packet delay |
| Jitter buffer | Holds packets briefly so they can be played at a steady pace |
| Packet loss concealment (PLC) | Filling a missing frame with a guess, not silence |
| MOS | Mean Opinion Score, 1 (bad) to 5 (excellent). Estimated here with the E-model |
| SFU / MCU | Media servers: forward streams (SFU) or mix them (MCU) |
| WebRTC | Real-time audio and video in browsers: ICE, DTLS-SRTP, Opus, built in |

## The trade-off this module measures

A jitter buffer waits. Wait longer and late packets still make it, but the call has more delay. Wait less and the call feels immediate, but late packets are thrown away and the speaker gets concealed frames. There is no setting that is best on every network, which is why real buffers adapt.

Bandwidth matters less than people expect: a G.711 call is 80 kbps each way with headers, Opus about 40 kbps. Steadiness matters more than speed.

## When to use what

- **SIP:** phone networks, carriers, desk phones, PBXs and contact centres. Interoperability is the reason.
- **WebRTC:** browsers and apps. It brings encryption, NAT traversal and good codecs for free.
- **A managed platform:** when you want calling without running media servers. On Azure, Azure Communication Services provides calling SDKs, phone numbers and Direct Routing to your own SIP trunks.
- **Your own media servers** (SFUs, Asterisk, FreeSWITCH): when you need control over routing, recording or processing, and can operate them.

## What it costs, and how it fails

- One-way audio: almost always NAT, or SDP advertising an address the far side cannot reach.
- Choppy audio: jitter or loss, often on Wi-Fi. Look at RTCP reports: they carry jitter and loss.
- Echo, talk-over: delay above 300 ms one way, or no echo cancellation.
- Calls that drop at 30 seconds: often a missing ACK, or a NAT forgetting the signalling flow.
- Media servers cost CPU per call, not per request. Transcoding (changing codecs) costs most.

## Read

- [RFC 3550: RTP](https://www.rfc-editor.org/rfc/rfc3550), section 6.4.1 and appendix A.8 for interarrival jitter
- [RFC 3261: SIP](https://www.rfc-editor.org/rfc/rfc3261), sections 1 to 4 for the overview
- [WebRTC API](https://developer.mozilla.org/en-US/docs/Web/API/WebRTC_API), MDN
- [ITU-T G.107: the E-model](https://www.itu.int/rec/T-REC-G.107)
- [Azure Communication Services overview](https://learn.microsoft.com/azure/communication-services/overview), Microsoft Learn

## Files you will touch

- `labs/20-voice/jitter.py`: `JitterBuffer`, `interarrival_jitter()`, and the challenge `AdaptiveJitterBuffer`
- `results/20-voice.md`: your measurements and answers

Next: [the lab](lab.md).
