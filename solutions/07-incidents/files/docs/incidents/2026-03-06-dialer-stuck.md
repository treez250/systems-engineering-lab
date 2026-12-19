# Postmortem: calls stopped ringing for 28 minutes (2026-03-06)

A reference postmortem for the module 07 challenge. Blameless: it names systems and decisions, not people.

## Summary

From 14:02:17 to 14:30:32 UTC, CallHub accepted new calls but did not ring them. 123 calls rang more than
60 seconds late; the worst waited about 28 minutes. The API returned success the whole time, so no alert
fired. A customer told us at 14:09:40. A restart at 14:29:30 cleared it.

## Impact

| Measure | Value | Source |
|---|---|---|
| Calls delayed more than 60 s | 123 | data/calls.csv |
| Most affected tenant | acme-health | data/calls.csv |
| Time from start to detection | 7.4 minutes, by a customer | tickets.log, metrics.jsonl |
| Time from detection to fix | 20 minutes | ops.log |
| API errors | 0 | metrics.jsonl (api_5xx) |

## Timeline (UTC)

| Time | Event | Evidence |
|---|---|---|
| 13:55:03 | Billing deploy (invoice footer wording) | deploys.log |
| 14:02:17 | Dialer's last loop. It is blocked from here on | metrics.jsonl: dialer_last_tick stops moving |
| 14:02:30 | Queue starts to grow | metrics.jsonl: calls_queued |
| 14:09:40 | First customer ticket | tickets.log |
| 14:13:31 | On-call paged by support. No automatic alert existed | ops.log |
| 14:15:20 | API dashboards green. This misleads the response | ops.log |
| 14:21:05 | Billing deploy rolled back. No effect | ops.log, deploys.log |
| 14:28:58 | Thread dump shows the dialer stuck reading from the carrier | ops.log |
| 14:29:30 | Restart | ops.log |
| 14:29:34 | Dialer loops again and drains the queue | metrics.jsonl |
| 14:30:32 | Last delayed call rings | calls.csv |
| 14:41:00 | Carrier confirms some connections stopped responding 14:02 to 14:40 | ops.log |

## What happened

The carrier held some connections open without answering. CallHub's dialer called the carrier with no
timeout, so it waited on one of those connections forever. The dialer is a single loop, so every later
call waited behind it. The API does not depend on the dialer, so it stayed fast and healthy.

## What we know, and what we do not

Proven by the evidence:
- The dialer stopped at 14:02:17 and started again only after the restart.
- The 13:55 deploy did not cause this. It changed invoice wording. The dialer kept looping for 7 minutes
  after it. Rolling it back changed nothing.

Likely, not proven:
- The stuck connection was one of those the carrier describes. We have no client-side socket log to
  show which request hung.

Unknown:
- Whether calls queued during the outage ever reached the carrier twice. The carrier has not said.

## Contributing factors

1. No timeout on carrier calls. One hung connection could block the dialer forever.
2. One dialer loop. A single stuck call blocked all calls behind it.
3. Our health signals measured the API, not the outcome customers care about (calls ringing).
4. The most recent deploy drew attention for 6 minutes because it was recent, not because of evidence.

## What went well

- Support escalated quickly. The thread dump found the cause in under a minute once someone looked.

## Corrective actions

| Action | Type | Prevents |
|---|---|---|
| Timeout of 2 s on every carrier call; retries with backoff; circuit breaker (module 06) | Fix | The hang itself |
| Alert when dialer_last_tick is older than 30 s, or calls_queued grows for 2 minutes | Detect | Silent outages |
| SLO on "calls ring within 10 s of creation", not only on API success (module 05) | Detect | Measuring the wrong thing |
| Run several dialer workers, each with its own timeout | Contain | One stuck call blocking all |
| Runbook step: "Check the thread dump before rolling back a deploy" | Respond | Acting on recency, not evidence |
