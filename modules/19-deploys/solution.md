# Module 19 reference solution

Spoilers. See it with `./lab solution 19`.

## lifecycle.py

```python
def on_sigterm(signum, frame):
    if app.draining:
        return
    app.draining = True                      # /healthz -> 503
    threading.Thread(target=drain, daemon=True).start()

def drain():
    deadline = time.monotonic() + grace_seconds
    while app.in_flight() > 0 and time.monotonic() < deadline:
        time.sleep(0.05)
    server.shutdown()

signal.signal(signal.SIGTERM, on_sigterm)
```

The handler runs on the main thread, which is inside `serve_forever()`; calling `server.shutdown()` there would wait for itself forever. Hence the thread.

## rollout.py

Step through 5, 25, 50, 100: set weights, run the step, add totals, and if v2's error rate for that step is above 2%, set `{"v1": 100, "v2": 0}` and return `rolled_back`.

## Measured on the author's Mac

| Release | Result | Customer errors |
|---|---|---|
| Big bang, healthy v2 | promoted | 0 |
| Big bang, broken v2 | promoted | 230 of 800 |
| Canary, healthy v2 | promoted at 5, 25, 50, 100 | 0 |
| Canary, broken v2 | rolled back at 5% | 2 of 200 |

In Docker, `docker stop` delivered SIGTERM to CallHub (process 1 through `exec`), which drained and exited with code 0 in 0.6 s.

## The questions

1. Test v2 before it takes customer traffic: a smoke test or synthetic traffic against the new revision (Container Apps gives each revision its own URL), or a "dark" canary that copies requests without returning the answers.
2. It is cut off at SIGKILL after 25 s. Media services stop taking new calls, keep the instance alive until its calls end (a long grace period, or scale-in only of empty instances), and hand off where the protocol allows.
3. Renaming or dropping a column the old version still reads. Module 8: expand, migrate, switch, and only then contract.

## Challenge: Dockerfile

`python:3.12-slim`; environment for host, port, database path and `PYTHONPATH`; a `callhub` user with uid 10001 that owns `/data`; copy only `apps/callhub` and `config`; `USER callhub`; `EXPOSE 8080`; a `HEALTHCHECK` using Python's own `urllib` (no curl in a slim image); `CMD ["sh", "-c", "python -m callhub seed && exec python -m callhub serve"]`. The dockerignore starts with `*` and allows back only `apps/callhub` and `config`. The image built in 2 seconds with the base image cached, and ran as `uid=10001(callhub)`.
