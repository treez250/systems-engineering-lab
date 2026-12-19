# Module 19 review (25 min)

## Cheat sheet

- On SIGTERM: report not ready, finish in-flight work, stop, exit 0, all within the grace period.
- Process 1 must be your app: exec-form CMD, or `exec` at the end of `sh -c`.
- Call `server.shutdown()` from another thread.
- Readiness decides traffic; liveness decides restarts. Do not confuse them.
- Canary: small share, gate on metrics, increase, or roll back by weight.
- Old and new run together during every deploy: keep schemas and APIs backward compatible.
- Images: pinned base, non-root user, health check, tight build context, no secrets.
- Azure Container Apps: revisions, traffic weights, probes, ACR with managed identity.

## Flashcards

<details><summary>What is the difference between SIGTERM and SIGKILL?</summary>

SIGTERM asks the process to stop and can be handled. SIGKILL ends it immediately and cannot be caught.

</details>

<details><summary>Why must the app be process 1 in the container?</summary>

The platform sends SIGTERM to process 1. If that is a shell that does not forward signals, your app never hears it and is killed at the end of the grace period.

</details>

<details><summary>Readiness or liveness: which one should fail while draining?</summary>

Readiness. The app is healthy, it just should not get new traffic. Failing liveness would get it restarted.

</details>

<details><summary>How is a rollback done with Container Apps revisions?</summary>

Set the new revision's traffic weight to 0 (and the old one's to 100). No rebuild or redeploy.

</details>

<details><summary>Canary or blue-green?</summary>

Blue-green switches everyone at once and back instantly. Canary limits who sees a bad version, but needs metrics and time.

</details>

## Interview questions

**1. How do you deploy without downtime?**
Run old and new side by side (rolling, blue-green or canary), route traffic only to ready instances, drain old instances gracefully, and keep data and API changes backward compatible. Automate rollback on bad metrics.

**2. What makes a good container image?**
A small, pinned base; a non-root user; only what the app needs (multi-stage builds, a tight build context); no secrets; a health check; the app as process 1; configuration from the environment.

**3. Walk me through what happens when Kubernetes or Container Apps stops a container.**
It stops routing new traffic (readiness, endpoints), sends SIGTERM, waits for the grace period, then sends SIGKILL. The app should drain within that window.

## Explain it without notes

Draw the timeline from SIGTERM to exit, with the load balancer, a request in flight, and the grace period.

## Write a decision record

`docs/architecture/adr-1901-releases.md`: how CallHub is packaged, which release strategy it uses on Azure Container Apps, the canary gates, and how long it drains.

## Portfolio write-up

```markdown
## Graceful shutdown and canary releases

**Problem.** Deploys cut off requests in flight; a bad release reached every customer.
**Approach.** (SIGTERM drain with readiness; gated canary with automatic rollback; a non-root, pinned, health-checked image)
**Evidence.** (the slow request survives SIGTERM; a broken release reached 2 customers instead of 230; the container exits 0 on docker stop)
**Tradeoffs.** (slower releases; small canary samples)
**Next improvement.** (for example: latency and saturation gates, and the release on Azure Container Apps)
```
