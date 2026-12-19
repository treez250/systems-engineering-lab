# CallHub service level objectives

Fill this in during module 5. Keep it short enough that on-call reads it.

## SLIs

| Name | Good event | Valid events | Source |
|---|---|---|---|
| API availability | status below 500 | requests to /v1/ routes | var/logs/access.jsonl |
| API latency | finished within ___ ms | requests to /v1/ routes | var/logs/access.jsonl |
| Webhook delivery (challenge) | delivered within 60 s | deliveries older than 60 s, or delivered | webhook_deliveries table |

## Objectives

| SLI | Target | Window |
|---|---|---|
| API availability | ___% | 30 days |
| API latency | ___% | 30 days |

## Alerts

| Rule | Long window | Short window | Burn | Action | Who |
|---|---|---|---|---|---|
| Fast burn | 1 h | 5 min | 14.4x | page | |
| Slow burn | 6 h | 30 min | 6x | page | |
| Steady burn | 3 days | 6 h | 1x | ticket | |

## When the budget is spent

What the team stops doing, what it does instead, and who decides when to resume.
