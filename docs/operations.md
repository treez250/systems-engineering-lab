# Operating CallHub

Fill this in during module 10. Write it for someone who has never seen CallHub, at 3 a.m.

## Components

| Component | What it is for | Where it lives | How it fails | How to recover |
|---|---|---|---|---|
| API process | | `./lab serve` | | |
| Dialer worker | | inside the API process | | |
| Webhook worker | | inside the API process | | |
| Database | | `var/callhub.db` (+ `-wal`) | | |
| Routing config | | `config/routing.json` | | |
| Access log | | `var/logs/access.jsonl` | | |

## Dependencies

| Dependency | Version | Why it exists | What we would do without it |
|---|---|---|---|
| Python | 3.11+ | | |
| SQLite | bundled with Python | | |

## Bring it up from nothing

1.
2.
3.

## Backups

- Schedule:
- Where they go (and the off-machine copy):
- Retention:
- How to restore:

## Recovery targets (measured, not hoped)

| | Target | Last measured | Date |
|---|---|---|---|
| RPO | | | |
| RTO | | | |
