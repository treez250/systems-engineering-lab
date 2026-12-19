# Module 7 lab: cause an outage, end it, write it up, prevent it

Three terminals. Terminal 1 runs CallHub. Terminal 2 runs traffic. Terminal 3 is you, on call.

**Time: about 5 hours in all.** Study guide 45 min, lab 3 h, challenge 1 h, review 30 min. Each stage below shows its own time.

**Warm-up first:** about 2 h 33 min. Rebuild modules 0 to 6 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-07-incidents
```

## Stage 1. Run the baseline (20 min)

Terminal 1:

```bash
./lab reset
./lab setup
./lab serve
```

Terminal 2:

```bash
python3 labs/07-incident/traffic.py
```

It prints a line every 5 seconds and saves `results/07-incident/timeline.csv`:

```text
time (UTC)  requests  errors   p50 ms   p99 ms   max ms
17:35:25         348       0      3.8     25.6     42.5
17:35:30         349       0      3.6     22.8     44.7
```

About 20% of calls go to SIP extensions on a customer's PBX, such as `sip:frontdeskreceptionmain3@pbx.example`.

Terminal 3, look at the normal state:

```bash
curl -s localhost:8080/healthz
python3 labs/07-incident/deploy.py --history
```

- [ ] I know the normal request rate and p99 on my machine

## Stage 2. Trigger the incident (30 min)

Terminal 3, the "harmless" change:

```bash
python3 labs/07-incident/deploy.py labs/07-incident/configs/v4-partner-sip.json
```

Watch terminal 2. On the author's laptop:

```text
17:35:35         196       0      3.5   1316.4   1385.1
17:35:40          26       0    447.6   3119.0   3119.0
17:35:45          41       0    389.8   1317.9   1317.9
17:35:50          16       0    880.3   3980.6   3980.6
```

You are on call. Before you read on, try to find the cause yourself, using only evidence:

- What changed, and when? (`deploy.py --history`, `/healthz` shows `routing_version`)
- Which requests are slow? (`var/logs/access.jsonl`, `/metrics` latency buckets)
- Is it every endpoint or one? Try `time curl -s localhost:8080/healthz`.

Then **mitigate**:

```bash
python3 labs/07-incident/deploy.py --rollback
```

Recovery should show within one 5-second line. Leave traffic running a little longer, then stop it with Ctrl-C.

Now prove the cause offline, away from production:

```python
import re, time
rule = re.compile(r"^sip:([a-z0-9]+\.?)+@partner\.example$")
for user in ["frontdeskreception", "frontdeskreceptionmain", "afterhoursnurselinepager7"]:
    start = time.perf_counter(); rule.search(f"sip:{user}@pbx.example")
    print(len(user), "chars:", round((time.perf_counter() - start) * 1000), "ms")
```

Each extra character roughly doubles the time.

- [ ] I mitigated before I had proven the cause, and I can explain why that order is right
- [ ] I measured the regex on its own and saw the doubling

## Stage 3. Write the postmortem, then prevent a repeat (1 h 30 min)

**The postmortem.** Copy `docs/incidents/TEMPLATE.md` to `docs/incidents/<today>-routing-regex.md`. Use `results/07-incident/timeline.csv` and `var/deploys.log` for the timeline. Every timeline line names its evidence. Separate proven, likely and unknown.

**The prevention.** Two parts.

1. `apps/callhub/callhub/routing/validate.py`, `problems(raw)` returns a list of problems:
   - shape: integer `version` of at least 1; a `rules` list; each rule has string `name`, `pattern`, `queue`
   - rule names unique; queue names match `^[a-z0-9][a-z0-9-]{0,63}$`
   - every pattern compiles
   - every pattern is fast on hostile input

   For the last check you cannot simply time `re.search` in the same process: a runaway pattern never returns, and Python cannot interrupt it. Run the patterns in a child process (`subprocess` with `sys.executable -c ...`) with a time limit, and kill it if it runs over. Have the child print which pattern it is starting, so you can name the culprit. Feed it inputs built to blow up: long runs of letters ending in something that makes the match fail.

2. `routing/rules.py`: in `reload()`, run `problems()` before accepting a new file. If there are problems, keep the last good rules and set `last_error`.

`deploy.py` already calls `problems()`. With your code in place it refuses the v4 config.

```bash
./lab check 07
```

- [ ] `test_validation.py` passes

## Stage 4. Measure and explain (30 min)

Run the incident again with your fix in place:

```bash
python3 labs/07-incident/deploy.py labs/07-incident/configs/v4-partner-sip.json
python3 labs/07-incident/deploy.py labs/07-incident/configs/v5-partner-sip-fixed.json
```

The first is refused, naming `partner-sip`. The second deploys, and traffic is unaffected.

Also try the back door: copy v4 straight over `config/routing.json` while traffic runs. CallHub should keep serving with the old rules and report the problem in `/healthz` as `routing_error`.

Answer in your postmortem's corrective actions:

1. Which of your changes prevents the problem, and which only limits the damage?
2. What would a staged rollout look like for routing config?
3. What does validation still miss? (Think: a fast rule that sends every call to the wrong queue.)

**What this does not prove:**

- That your hostile inputs catch every slow pattern. They catch the common shapes. Engines without backtracking (RE2) remove the whole class.
- That validating in the deploy tool is enough. Anything that writes the file directly skips it, which is why `reload()` checks too.

- [ ] Postmortem written with timeline, impact, contributing factors and corrective actions

## Stage 5. Save it to Git (10 min)

```bash
./lab check 07
git status
git add -A
git status
git commit -m "Module 7: routing config validation and postmortem"
git push -u origin module-07-incidents
gh pr create --fill --base main
```

The second `git status` should list your work (routing/validate.py, routing/rules.py, your postmortem in docs/incidents/, results/07-incident/) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: reconstruct a past incident (1 h)

Less help. `labs/07-incident/past-incident/data/` holds the evidence from a different outage on 2026-03-06: call records, metrics snapshots, the deploy log, support tickets and the on-call log. The API was green throughout.

Fill in `labs/07-incident/past-incident/answers.json`:

- `impact_start` and `impact_end` (UTC, HH:MM:SS)
- `detected_at`, and `minutes_to_detect`
- `calls_delayed_over_60s`
- `worst_affected_tenant`
- `did_the_1355_deploy_cause_it` (true or false)

The tests work out the answers from the data themselves and compare. Then write the postmortem for it, in `docs/incidents/2026-03-06-dialer-stuck.md`. Pay special attention to what the 13:55 deploy did, and did not, do.

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 07
git add -A
git status
git commit -m "Module 7 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
