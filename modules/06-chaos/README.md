# Module 6. Chaos engineering: break it on purpose, before it breaks on its own

Inspired by Netflix's public writing on Chaos Monkey and the Simian Army.
Time: about 6 hours in all (study guide 50 min, lab 3 h 20 min, challenge 1 h 15 min, review 30 min). You build: timeouts, retries with jitter, and a circuit breaker for the carrier. Challenge: polite webhook retries and a receiver that counts each event once.

![Chaos experiments](diagram.svg)

## The problem, as a story

Everything works in testing. Then, one afternoon, the carrier's API stops answering, without refusing or erroring. Connections just hang.

CallHub's dialer waits. It has no timeout, so it waits forever. The carrier recovers after ten minutes. CallHub does not: the dialer is still waiting on a connection that will never answer. Calls queue up until someone restarts the process. Module 7's past incident is exactly this.

Nobody wrote a bug, exactly. Nobody had ever watched the system fail that way.

## What chaos engineering is

Not breaking things at random. It is an experiment:

1. **Steady state:** pick a measurable sign that the system works. "Every call rings within 20 seconds."
2. **Hypothesis:** "This stays true when the carrier hangs for 3 seconds."
3. **Inject one fault**, as realistic as you can, as small as you can.
4. **Measure.** Did the steady state hold? Did it recover? Was any work lost or duplicated?
5. **Fix and repeat.**

Netflix ran Chaos Monkey in production to make sure losing a server was routine. You run yours on a laptop, against a fake carrier and a fake customer.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Timeout | The longest you will wait. Every network call needs one |
| Retry | Try again after a failure that might be temporary |
| Exponential backoff | Wait longer after each failure: 0.2 s, 0.4 s, 0.8 s... |
| Jitter | Randomize the wait, so many clients do not retry in lockstep |
| Full jitter | Wait a random time between 0 and the backoff ceiling |
| Circuit breaker | After N failures in a row, stop calling for a while and fail fast. Then let one trial call through |
| Blast radius | How much one failure can take down with it |
| At-least-once | Every event is delivered, some more than once. Receivers must de-duplicate |

## The failure modes worth testing

| Fault | What naive code does | What you want |
|---|---|---|
| Slow dependency | Waits, holds threads | API stays fast; a queue absorbs it |
| Errors | Retries immediately, forever | Bounded retries with backoff |
| Hang | Waits forever | Timeout, then retry or fail |
| Lost response | Retries and duplicates the work | Retry with an idempotency key |
| Process killed mid-work | Loses or repeats work | Durable state; work resumes; receivers de-duplicate |
| Downstream outage | Hammers it, then floods it on recovery | Backoff and jitter; give up eventually |

## How the pieces fit

- **Timeout** turns a hang into an error.
- **Retry with backoff and jitter** turns a short error into a success, without a thundering herd.
- **Idempotency key** makes the retry safe when the first attempt might have worked.
- **Circuit breaker** stops wasting time on a dependency that is clearly down, and limits blast radius.

Order matters. Without a timeout, nothing else runs. Without an idempotency key, retries cause the second worst outcome: ringing a customer twice.

## When to use it, and what it costs

- Run experiments when a dependency changes, before launches, and on a schedule. Start in a test environment.
- Costs: the harness, time, and the courage to watch things fail.
- Failure modes: experiments too big to learn from; faults nobody would see in real life; no steady-state metric, so "it seemed fine" becomes the result.

## On a voice platform

Carriers, speech providers, translation models and customer webhooks are all remote, and all fail in all six ways above. A call placed twice, or a call that never rings, is visible to a real person immediately.

## Read

- [The Netflix Simian Army](https://techblog.netflix.com/2011/07/netflix-simian-army.html), Netflix Tech Blog, 2011
- [Principles of Chaos Engineering](https://principlesofchaos.org/)
- [Designing robust and predictable APIs with idempotency](https://stripe.com/blog/idempotency), Stripe, for retries with backoff and jitter on the client side

## Files you will touch

- `apps/callhub/callhub/platform/resilience.py`: backoff, retry, circuit breaker
- `apps/callhub/callhub/calls/provider.py`: a timeout and an idempotency key for the carrier
- Challenge: `notifications/retry.py` and `labs/06-chaos/receiver_logic.py`

Next: [the lab](lab.md).
