# Module 7 reference solution

Spoilers. See it with `./lab solution 07`.

## validate.py

Shape checks first, then `re.compile` for each rule, then one speed check for all compiled patterns together:

- A child process gets the patterns on stdin and a corpus of hostile inputs as an argument.
- Before each pattern it prints the pattern's index and flushes.
- The parent waits at most 1 second (`communicate(timeout=1.0)`). On timeout it kills the child, reads what was printed, and names the last pattern that started.

The corpus targets the usual shapes: long runs of letters ending in a character that makes the match fail, repeated `a1.` segments, long digit runs ending in `x`. A healthy config checks in a few milliseconds plus the cost of starting a process.

## rules.py

`reload()` parses the JSON, runs `problems()`, and raises if there are any, so the existing `except` keeps the last good rules and records `last_error`. `/healthz` shows it.

## Measured on the author's laptop

Starter, during the incident: requests per 5 seconds fell from about 350 to between 16 and 41; p50 rose from 3.6 ms to as much as 880 ms; p99 from 25 ms to 3,981 ms. Recovery came within one 5-second window of the rollback. The bad rule on its own: 27 ms for a 19-character name, 54 ms for 20, and about 1 second for 24.

With the fix: `deploy.py` refuses v4 in about a second, naming `partner-sip`; v5 deploys; copying v4 over the live file leaves version 3 serving.

## The challenge answers

```json
{"impact_start": "14:02:17", "impact_end": "14:30:32", "detected_at": "14:09:40",
 "minutes_to_detect": 7.4, "calls_delayed_over_60s": 123,
 "worst_affected_tenant": "acme-health", "did_the_1355_deploy_cause_it": false}
```

How to get them:

- **impact_start:** in `metrics.jsonl`, `dialer_last_tick` stops changing. Its frozen value is the last loop.
- **impact_end:** the largest `rang_at` among calls that rang more than 60 s after `created_at`.
- **detected_at:** the first line of `tickets.log`. No alert fired: that is itself a finding.
- **calls_delayed_over_60s / worst tenant:** count those delayed calls, then group by tenant.
- **the deploy:** it changed invoice wording; the dialer kept looping for 7 minutes after it; rolling it back changed nothing; the carrier later confirmed hanging connections from 14:02.

A full reference postmortem is in `docs/incidents/2026-03-06-dialer-stuck.md` after `./lab solution 07 --apply`.

## Alternatives

- RE2-style engines guarantee linear time, at the cost of some features (backreferences).
- Python 3.11 added possessive quantifiers and atomic groups, which let you write patterns that cannot backtrack.
- Staged rollout: apply new routing config to one tenant, watch its latency, then everyone.
