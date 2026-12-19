# Runbook: alert name

## What this alert means

One sentence, in customer terms. Which SLO it protects.

## First five minutes

1. Confirm it is real: where to look, what "bad" looks like.
2. Check for a recent change: `python3 labs/07-incident/deploy.py --history`, recent deploys.
3. Mitigate if a recent change is a plausible cause: the exact rollback command.
4. Tell people: who, where.

## Diagnose

- `curl -s localhost:8080/healthz`
- `curl -s localhost:8080/metrics`
- `curl -s localhost:8080/debug/threads` (look for threads stuck in the same place)
- `tail -n 100 var/logs/access.jsonl`

## Fix and verify

What "recovered" looks like, with numbers.

## Afterwards

Open a postmortem from `docs/incidents/TEMPLATE.md` if customers were affected.
