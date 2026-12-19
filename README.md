# Systems engineering lab

Hands-on modules on how real systems stay correct, fast, reachable and recoverable, and how to choose the right database, each one built, broken and measured on a small call-session platform that runs on your laptop. A short Git module comes first, and every module ends with your work saved to Git.

Read the idea. Break the system on purpose. Fix it. Prove the fix with numbers. Commit it.

![CallHub, the system you build and break](docs/architecture/callhub.svg)

## Start in one minute

You need Python 3.11 or newer. Nothing to install.

```bash
./lab doctor     # check your tools
./lab setup      # create the database and two demo tenants
./lab serve      # CallHub on http://127.0.0.1:8080
```

In a second terminal:

```bash
./lab test       # the core tests, which always pass on a clean checkout
./lab progress   # which modules you have finished
```

Then open `workshop/index.html` in a browser, or start with [Module 0: Git](modules/00-git/README.md).

## The modules

| # | Module | Inspired by | You build | Time | Proof |
|---|---|---|---|---|---|
| 0 | [Git: save every project](modules/00-git/README.md) | Pro Git | Your first branch, commit and pull request | 2 hours | `./lab check 00` passes |
| 1 | [API design that survives retries](modules/01-api-design/README.md) | Stripe | Idempotency keys; date-based versions | 5 hours | 20 racing retries create 1 call |
| 2 | [A modular monolith with enforced boundaries](modules/02-modular-monolith/README.md) | Shopify | An import checker; events instead of a cycle | 4 hours | 2 violations found, 0 left |
| 3 | [Latency: measure before you guess](modules/03-latency/README.md) | Jeff Dean | Percentiles; a benchmark; one justified fix | 4 hours | Health check 649 us to 106 us |
| 4 | [Postgres performance](modules/04-postgres-performance/README.md) | Figma | Four indexes for five queries; keyset paging | 4 and a half hours | 5,648 pages read to 25 |
| 5 | [SLOs and burn-rate alerts](modules/05-slos/README.md) | Google SRE | An SLO calculator, alerts, a report | 4 hours | Pages only when it matters |
| 6 | [Chaos engineering](modules/06-chaos/README.md) | Netflix | Timeouts, jittered retries, a circuit breaker | 6 hours | 4 failing experiments pass |
| 7 | [Incidents and postmortems](modules/07-incidents/README.md) | Cloudflare | A live outage, its postmortem, config validation | 5 hours | The bad config is refused |
| 8 | [Live migrations](modules/08-live-migrations/README.md) | Discord | Expand and contract with a resumable backfill | 4 and a half hours | 200,000 rows moved, 0 failed writes |
| 9 | [Capacity and backpressure](modules/09-capacity/README.md) | WhatsApp | A bounded queue with honest 429s | 4 hours | p99 held near 520 ms at 2x load |
| 10 | [A boring stack you can restore](modules/10-boring-stack/README.md) | Zerodha | Verified backups and a timed restore drill | 4 and a half hours | A damaged backup is refused |
| 11 | [Cloud, rented or owned](modules/11-cloud-costs/README.md) | 37signals | A cost model and a decision memo | 4 hours | Shows when the answer flips |
| 12 | [Reaching any device: NAT traversal](modules/12-tailscale/README.md) | Tailscale | Relay first, then a direct path through two NATs | 5 hours | Direct in 384 ms; relay for hard NATs |
| 13 | [Choosing a database](modules/13-databases/README.md) | Designing Data-Intensive Applications | Search, graph, rollup, cache and vector stores, plus a field guide to every database type on Azure and AWS | 5 hours | Keyword search finds 40% of refund requests; vectors find the rest |
| 14 | [Inside a database](modules/14-storage-engine/README.md) | Designing Data-Intensive Applications, Bitcask | A crash-safe key-value store with compaction; an SSTable | 5 and a half hours | Survives a torn write; compaction 3.84 MB to 2.29 MB |
| 15 | [Transactions and replication](modules/15-transactions/README.md) | Designing Data-Intensive Applications, PostgreSQL docs | No overspending under 20 concurrent requests; replica reads that never go stale; write skew on PostgreSQL | 4 and a half hours | 4,740 free credits to 0; 4,906 stale reads to 0 |
| 16 | [MongoDB and Cosmos DB](modules/16-documents/README.md) | MongoDB schema patterns, Azure Cosmos DB docs | Validation, compound and TTL indexes, aggregation, bounded arrays on real MongoDB; Atlas or Cosmos DB stage | 4 and a half hours | COLLSCAN of 20,000 to an index walk of 20 |
| 17 | [Caching and queues](modules/17-cache-queue/README.md) | Azure Architecture Center patterns, Kafka and Event Hubs | A cache with jitter and single flight; a peek-lock queue with dead-lettering; a replayable log | 5 hours | Stampede 50 queries to 1; 495 of 500 jobs done once despite crashes |
| 18 | [Security basics](modules/18-security/README.md) | OWASP Top 10 and API Security Top 10 | Fixes for injection, cross-tenant access, password storage, forged tokens and brute force; a secret scanner | 5 hours | 0 of 5 attacks blocked to 5 of 5 |
| 19 | [Containers and deploys](modules/19-deploys/README.md) | Azure Container Apps and Kubernetes docs | Graceful shutdown on SIGTERM; a gated canary with rollback; a production Dockerfile | 4 and a half hours | Broken release: 230 customer errors to 2 |
| 20 | [Real-time voice](modules/20-voice/README.md) | RFC 3261, RFC 3550, the E-model, WebRTC | A jitter buffer, RFC 3550 jitter, and an adaptive buffer | 5 hours | Best delay: 40 ms on a LAN, 200 on 4G |

The proofs are the reference solution's measurements on the author's laptop. Yours will differ; that is the point of measuring.

Times are estimates for someone new to the topic, including the challenge and review; each lab also shows the time for every stage. The modules take about 96 hours. Go in order: 0, then 1 to 20.

## The rep ladder

Start at the beginning. Before every module you rebuild every earlier module from the untouched starter code, from memory: before module 2 you redo 0 and 1, before module 3 you redo 0, 1 and 2, and so on. Each rep says what to build and in what order, never the code, and adds a twist that changes every round, so you have to work it out instead of replaying keystrokes.

Every module has a `warmup.md` (the **Warm-up** tab on the workshop site) that walks you through that round step by step: a throwaway branch from the `course-start` tag, each rep with its twist and its exact checks, then back to `main`. The warm-ups add about 78 hours, roughly 174 hours in all, and get faster every round. How it works: [modules/LADDER.md](modules/LADDER.md).

## How every module works

| Part | File | What you do |
|---|---|---|
| Study guide | `README.md` | The problem as a story, vocabulary, the mechanism, costs, failure modes, reading list |
| Diagram | `diagram.svg` | Where state lives and what happens when something fails |
| Warm-up | `warmup.md` | Rebuild every earlier module as a speed rep, play by play |
| Guided lab | `lab.md` | Start a branch, then four stages: run the baseline, trigger the problem, implement the change, measure and explain. Then save it to Git |
| Challenge | end of `lab.md` | A variation with less help |
| Checks | `tests/moduleNN/` | `./lab check NN`. Each test name states one rule |
| Reference | `solution.md`, `solutions/` | `./lab solution NN` shows a diff and changes nothing |
| Review | `review.md` | Cheat sheet, flashcards, interview questions, a decision record, a portfolio write-up |

Each finished module becomes one pull request: problem, change, verification, limits. The template is in `.github/PULL_REQUEST_TEMPLATE.md`, and [Module 0](modules/00-git/README.md) shows every Git command, plus how to put any new project on GitHub.

## What is in the repository

| Path | Contents |
|---|---|
| `apps/callhub/` | CallHub: a call-session and webhook platform, standard library only |
| `modules/` | The Git module and the twenty study guides, labs and reviews (module 13 adds a database field guide); `times.json` holds the time estimates |
| `labs/` | Experiment harnesses, load generators, fake carrier and webhook receiver |
| `tests/` | `core/` always passes; `moduleNN/` passes when you finish module NN |
| `solutions/` | Reference solutions, applied only on request |
| `docs/` | API contract, decision records, postmortems, runbooks, SLOs, operations |
| `benchmarks/`, `results/` | How to measure, and where your measurements go |
| `workshop/` | The same course as a website. Rebuild with `./lab workshop` |
| `tools/` | The boundary checker, backup and restore, the diagram and site builders |

## Ground rules

- **Every number is measured** and comes with its machine, versions and command.
- **Every lab says what it does not prove.**
- **No dependencies** in CallHub. Modules 4 and 15 use PostgreSQL, 16 MongoDB and 17 Redis, each through Docker on its own port. The Python drivers for 16 and 17 are in `labs/requirements-optional.txt` (`./lab venv` installs them in `var/venv`).
- **Synthetic data only.** No real customers, numbers or people anywhere.
- **The labs clean up after themselves.** `./lab reset` deletes `var/`. Every Docker stage ends with `docker compose ... down -v`.
- **Cloud stages are optional** and cost a little while they run. Each one ends by deleting its resource group.

## My progress

| Module | Checks | Write-up | Pull request |
|---|---|---|---|
| 0 | | | |
| 1 | | | |
| 2 | | | |
| 3 | | | |
| 4 | | | |
| 5 | | | |
| 6 | | | |
| 7 | | | |
| 8 | | | |
| 9 | | | |
| 10 | | | |
| 11 | | | |
| 12 | | | |
| 13 | | | |
| 14 | | | |
| 15 | | | |
| 16 | | | |
| 17 | | | |
| 18 | | | |
| 19 | | | |
| 20 | | | |

## Author and license

By Rob Treese ([@treez250](https://github.com/treez250)). MIT license: see [LICENSE](LICENSE).

## Credits

The modules are inspired by public engineering writing from Stripe, Shopify, Figma, Google, Netflix, Cloudflare, Discord, WhatsApp, Zerodha, 37signals and Tailscale, and by Jeff Dean's latency numbers. Each module links its sources. This project is not affiliated with any of them. All code, exercises and numbers here are original.
