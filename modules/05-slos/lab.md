# Module 5 lab: define "working", then alert only when it is not

**Time: about 4 hours in all.** Study guide 40 min, lab 2 h 20 min, challenge 45 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 1 h 43 min. Rebuild modules 0 to 4 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-05-slos
```

## Stage 1. Build the calculator (45 min)

Open `labs/05-slo/slo.py`. Implement, in this order: `availability`, `latency`, `error_budget`, `burn_rate`, then `firing_alerts`. Every docstring has a worked example. Check as you go:

```bash
./lab check 05
```

For `firing_alerts`: each window covers events with `now - window * time_scale < ts <= now`. A rule fires when both its windows burn faster than its threshold. `time_scale` lets the lab squeeze an hour into a minute.

- [ ] `SliTest` and `AlertTest` pass

## Stage 2. Run healthy traffic (20 min)

Terminal 1:

```bash
./lab reset
./lab setup
./lab serve
```

Terminal 2, 30 seconds of traffic:

```bash
./lab load --duration 30 --concurrency 2
```

A handful of `invalid_transition` errors are expected. The dialer and the load generator race to mark the same call ringing. They are 4xx, so they count as good.

```bash
python3 labs/05-slo/report.py --time-scale 0.0166667
```

`--time-scale 0.0166667` (one sixtieth) makes "1 hour" mean 60 seconds of log. Open `results/05-slo-report.html` in a browser. Availability should be 100% and no alert should fire.

- [ ] Healthy traffic: 100% available, no alerts

## Stage 3. Trigger the problem (20 min)

Stop CallHub (Ctrl-C). Start it with a fault: 10% of API requests fail with 500.

```bash
CALLHUB_FAULT_RATE=0.1 ./lab serve
```

Terminal 2, 90 seconds of traffic, then the report:

```bash
./lab load --duration 90 --concurrency 2
python3 labs/05-slo/report.py --time-scale 0.0166667
```

With the reference calculator, after 30 healthy seconds and 90 faulty ones:

```text
availability 94.306%  (139779/148219),  within 250 ms: 99.999%
error budget used: 1138.9%
  burn page: fast burn (long)            20.01x
  burn page: fast burn (short)           20.16x
  burn page: slow burn (long)            11.39x
  burn page: slow burn (short)           20.08x
  burn ticket: steady burn (long)        11.39x
  burn ticket: steady burn (short)       11.39x
alerts firing: page: fast burn, page: slow burn, ticket: steady burn
```

10% bad against a 0.5% budget is a 20x burn. Over the whole log it is 11.39x, because the first 30 seconds were healthy.

Try a fault run of only 40 seconds. The fast-burn page should NOT fire: its long window is not yet bad enough. Write down why that is the right behavior.

- [ ] I saw the fast-burn page fire, and saw it not fire for a shorter fault

## Stage 4. Write it down and explain (45 min)

Create `docs/slo.md` from the template already there. Fill in:

- the SLIs (exact definitions: which routes count, what is good)
- the targets and the window
- the alert rules, and who gets paged
- what happens when the budget is spent

Create `docs/runbooks/high-error-rate.md` from `docs/runbooks/TEMPLATE.md`: the first five minutes of the fast-burn page. Include checking `/metrics`, the access log, recent deploys (`python3 labs/07-incident/deploy.py --history`), and the thread dump.

Answer in `results/05-slos.md`:

1. Why does the fast-burn alert need the 5-minute window as well as the 1-hour one?
2. The latency SLI was 99.999% during the fault. Why is availability the only signal that moved?
3. What would you change if customers retried every failed request automatically?

**What this does not prove:**

- That 99.5% is the right target. That is a business decision.
- That the access log sees what customers see. Load balancers, DNS and the network can fail before a request reaches CallHub.
- Anything about the outcome customers care about (calls ringing). See the challenge and module 7.

- [ ] `docs/slo.md`, the runbook, and my results file are written

When you finish: `./lab reset` deletes the log (about 40 MB after this lab).

## Stage 5. Save it to Git (10 min)

```bash
./lab check 05
git status
git add -A
git status
git commit -m "Module 5: SLOs and burn-rate alerts"
git push -u origin module-05-slos
gh pr create --fill --base main
```

The second `git status` should list your work (labs/05-slo/slo.py, docs/slo.md, docs/runbooks/high-error-rate.md, results/) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: an SLO for webhook delivery (45 min)

Customers care whether events arrive, not whether CallHub's API answered.

Implement `delivery_sli(rows, threshold_seconds, now)`: "99% of webhook events are delivered within 60 seconds". The rules for undelivered rows are in the docstring. The report already calls it for the last section.

Then make it move: start the receiver with `./lab receiver --port 8090`, point CallHub at it (`POST /v1/webhook-endpoint` with `{"url": "http://127.0.0.1:8090/hooks"}`), take the receiver down with `curl -X POST localhost:8090/admin/mode -d '{"down": true}'`, generate traffic, and watch the delivery SLI fall while the API SLI stays at 100%.

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 05
git add -A
git status
git commit -m "Module 5 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
