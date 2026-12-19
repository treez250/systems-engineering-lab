# Module 19 lab: shut down gracefully, release gradually

**Time: about 4 and a half hours in all.** Study guide 45 min, lab 2 h 20 min, challenge 1 h, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 7 h 23 min. Rebuild modules 0 to 18 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-19-deploys
```

## Stage 1. Run the baseline (20 min)

Terminal 1:

```bash
./lab setup
./lab serve
```

Terminal 2: start a slow request, and stop CallHub while it runs, the way a platform does:

```bash
curl -sS "localhost:8080/debug/sleep?ms=3000" & sleep 0.5; kill -TERM $(pgrep -f "callhub serve"); wait
```

On the starter, curl prints `curl: (52) Empty reply from server`: the request in flight was cut off. Then the release experiment:

```bash
python3 labs/19-deploys/experiment.py
```

```text
release                             result          requests  customer errors  weights over time
v2 healthy                          promoted             800                0  v2 at 100%
v2 broken (30% of requests fail)    promoted             800              230  v2 at 100%
```

- [ ] I saw a request cut off by SIGTERM, and 230 customer errors from a big-bang release

## Stage 2. Plan both fixes (20 min)

Read `apps/callhub/callhub/platform/lifecycle.py` and `labs/19-deploys/rollout.py`. Write down:

- the order of the drain steps, and what each one protects
- for the canary: the steps, how many requests per step, and the error rate that should stop it. Why is 5% of 200 requests (about 10) a small sample, and what would you do with real traffic?

```bash
./lab check 19
```

- [ ] My drain steps and canary gates are written down

## Stage 3. Build them (1 h)

**Graceful shutdown (`lifecycle.py`):** in `install`, register a SIGTERM handler with `signal.signal`. In the handler: if already draining, return; set `app.draining = True`; start a thread that waits while `app.in_flight() > 0` (up to `grace_seconds`), then calls `server.shutdown()`. `serve()` already closes everything after that and exits 0.

**Canary (`rollout.py`):** for each step, set weights `{"v1": 100 - p, "v2": p}`, run `requests_per_step` requests, add up totals, and compute v2's error rate for that step. Above `max_error_rate`: set `{"v1": 100, "v2": 0}` and return `rolled_back`. After the last step: `promoted`.

Stuck for more than 30 minutes? `./lab solution 19` shows the reference as a diff.

- [ ] `GracefulShutdownTest` and `CanaryTest` pass

## Stage 4. Measure and explain (30 min)

Repeat the stage 1 commands. The slow request now completes with `{"slept_ms": 3000}`, and the server log says `SIGTERM: draining`.

```bash
python3 labs/19-deploys/experiment.py
```

With the reference solution:

```text
release                             result          requests  customer errors  weights over time
v2 healthy                          promoted             800                0  v2 at 5% -> 25% -> 50% -> 100%
v2 broken (30% of requests fail)    rolled_back          200                2  v2 at 5% -> 0%
```

Answer in `results/19-deploys.md`:

1. The broken release reached 2 customers instead of 230. What would make it reach none?
2. What happens to a 45-minute call during this drain with a 25-second grace period? What would a media service do instead?
3. Old and new versions served traffic together. What database change would break that, and which module showed the fix?

**What this does not prove:**

- That the gates are tuned: 10 requests at 5% is a small sample. Real canaries use more traffic, more time, and several metrics (errors, latency, saturation).
- Anything about scaling: replicas, autoscaling rules and capacity are separate decisions.

- [ ] Results file written

### Optional: on Azure Container Apps (about 45 minutes, small cost while it runs)

Do the challenge first: you need the Dockerfile. Then, from the repository root:

```bash
az login
az group create --name rg-lab19 --location eastus2
az acr create --resource-group rg-lab19 --name <uniqueregistry> --sku Basic
az acr build --registry <uniqueregistry> --image callhub:v1 --file labs/19-deploys/Dockerfile .
az containerapp env create --name env-lab19 --resource-group rg-lab19 --location eastus2
az containerapp create --name callhub --resource-group rg-lab19 --environment env-lab19 \
  --image <uniqueregistry>.azurecr.io/callhub:v1 --registry-server <uniqueregistry>.azurecr.io --registry-identity system \
  --target-port 8080 --ingress external --revisions-mode multiple --min-replicas 1
```

Release v2 as a canary: build `callhub:v2`, then `az containerapp update --name callhub --resource-group rg-lab19 --image <uniqueregistry>.azurecr.io/callhub:v2`. List revisions with `az containerapp revision list --name callhub --resource-group rg-lab19 -o table`, and split traffic with `az containerapp ingress traffic set --name callhub --resource-group rg-lab19 --revision-weight <v1-revision>=95 <v2-revision>=5`. Roll back by setting v2's weight to 0.

The app's database lives inside the container, so each revision starts empty: fine for this exercise, not for production (modules 13 to 16).

Delete everything when you are done: `az group delete --name rg-lab19 --yes --no-wait`. The environment and registry bill while they exist.

## Stage 5. Save it to Git (10 min)

```bash
./lab check 19
git status
git add -A
git status
git commit -m "Module 19: graceful shutdown and canary releases"
git push -u origin module-19-deploys
gh pr create --fill --base main
```

The second `git status` should list your work (platform/lifecycle.py, labs/19-deploys/rollout.py, results/19-deploys.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: a production-quality Dockerfile (1 h)

Write `labs/19-deploys/Dockerfile` (built from the repository root) and `labs/19-deploys/Dockerfile.dockerignore`. The checks want:

- a pinned base image (`python:3.12-slim`, never `:latest`)
- a non-root `USER`
- `EXPOSE 8080`, a `HEALTHCHECK`, and `CMD` in exec form, with `exec` if it goes through `sh -c`
- no secrets in `ENV` or `ARG`, and a build context that leaves out `var/` and `.git`

CallHub needs `CALLHUB_HOST=0.0.0.0` inside a container, a writable directory for its database, and `PYTHONPATH` pointing at `apps/callhub`. If Docker and the `python:3.12-slim` image are on your machine, the last check builds the image, waits for `/healthz`, stops the container and requires exit code 0. It deletes its image afterwards.

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 19
git add -A
git status
git commit -m "Module 19 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
