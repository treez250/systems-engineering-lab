# Module 19. Containers and deploys: ship without dropping calls

Inspired by the Azure Container Apps documentation on revisions and traffic splitting, and the Kubernetes documentation on pod termination.
Time: about 4 and a half hours in all (study guide 45 min, lab 2 h 20 min, challenge 1 h, review 25 min). You build: graceful shutdown for CallHub, and a canary release that promotes a healthy version step by step and rolls back a broken one on its own. Challenge: a production-quality Dockerfile.

![Drain, then canary](diagram.svg)

## The problem, as a story

A deploy goes out at 2 p.m. The platform replaces CallHub's containers one by one. Each old container gets SIGTERM and dies at once: every request in flight is cut off, and every call being created right then fails.

The new version has a bug that fails 30% of requests. It went to 100% of traffic in one step. By the time anyone noticed, 230 customers had seen errors, and rolling back meant another full deploy.

Both problems have standard fixes, and both are built into Azure Container Apps if your app cooperates.

## Vocabulary

| Term | Plain meaning |
|---|---|
| Image | A packaged filesystem and start command: your app and everything it needs |
| Container | A running image, isolated from others on the same machine |
| Registry | Where images are stored: Azure Container Registry, Docker Hub |
| SIGTERM / SIGKILL | "Please stop" (catchable) / "stop now" (not catchable) |
| Grace period | How long the platform waits between SIGTERM and SIGKILL |
| Draining | Finishing current work and refusing new work before stopping |
| Liveness / readiness probe | "Is it alive, or should it be restarted?" / "Should it get traffic right now?" |
| Revision | An immutable version of a container app (Azure Container Apps) |
| Blue-green | Run old and new side by side; switch all traffic at once; switch back if needed |
| Canary | Send a small share of traffic to the new version, watch it, then increase |
| Rollback | Put traffic back on the previous version. With revisions, it is a weight change, not a redeploy |

## Graceful shutdown, step by step

1. The platform sends SIGTERM.
2. The app marks itself not ready: `/healthz` answers 503, so the load balancer stops sending it traffic.
3. Requests already running finish.
4. The app stops its server and workers, and exits 0.
5. If it takes longer than the grace period, the platform sends SIGKILL.

Two details trip people up. Process 1 in a container must be your app, not a shell, or SIGTERM never reaches it (use `exec`, or the exec form of `CMD`). And `server.shutdown()` must be called from a different thread than the one serving.

## Releasing safely

| Strategy | How | Rollback | Cost |
|---|---|---|---|
| Big bang | Replace everything at once | Redeploy the old version | Cheapest; every user sees a bad release |
| Rolling | Replace instances a few at a time | Roll forward or back, slowly | Default on most platforms; old and new run together for a while |
| Blue-green | Two full environments; switch traffic | Switch back, instantly | Double capacity during the switch |
| Canary | A small share first, gated on metrics | Set the canary's weight to 0 | Needs good metrics and automation |

Whatever the strategy, old and new versions run at the same time, so the database schema must work for both: that is module 8's expand and contract.

## On Azure Container Apps

- **Revisions:** every deploy that changes the template creates a new revision. In multiple-revision mode, several stay active.
- **Traffic splitting:** `az containerapp ingress traffic set --revision-weight old=95 new=5`. Rollback is setting the new one to 0.
- **Probes:** liveness, readiness and startup probes per container. Without them, traffic can reach a container before it is ready.
- **Graceful termination:** Container Apps sends SIGTERM and waits before killing the container, so CallHub's drain logic matters there too.
- **Registry:** Azure Container Registry, pulled with a managed identity instead of a password.

## When to use it, and what it costs

- Graceful shutdown: always. It costs a few lines and makes every deploy, scale-in and node replacement invisible.
- Canary: for anything with real traffic and good metrics. It costs automation and the discipline to make versions backward compatible.
- Failure modes: no readiness probe; a shell as process 1; a grace period shorter than your longest request; a canary judged on too little traffic; schema changes that break the old version.

## On a voice platform

A call can last an hour, far longer than any grace period. Media services therefore drain differently: stop accepting new calls, keep existing ones until they end, and scale in only drained instances. Signalling and APIs use ordinary canaries.

## Read

- [Revisions in Azure Container Apps](https://learn.microsoft.com/azure/container-apps/revisions), Microsoft Learn
- [Traffic splitting in Azure Container Apps](https://learn.microsoft.com/azure/container-apps/traffic-splitting), Microsoft Learn
- [Health probes in Azure Container Apps](https://learn.microsoft.com/azure/container-apps/health-probes), Microsoft Learn
- [Pod lifecycle: termination of pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination), Kubernetes documentation

## Files you will touch

- `apps/callhub/callhub/platform/lifecycle.py`: `install()`
- `labs/19-deploys/rollout.py`: `canary()`
- `labs/19-deploys/Dockerfile` and `labs/19-deploys/Dockerfile.dockerignore`: the challenge

Next: [the lab](lab.md).
