"""What CallHub does when the platform asks it to stop.

REFERENCE SOLUTION for module 19. Explanation: modules/19-deploys/solution.md

Azure Container Apps, Kubernetes and Docker all stop a container the same way: they send SIGTERM,
wait for a grace period (30 seconds by default in Kubernetes), then send SIGKILL. In between,
the app must:
  1. report itself as not ready (app.draining = True makes /healthz answer 503), so no new traffic
     is routed to it,
  2. let requests that are already running finish (app.in_flight() counts them),
  3. stop the server (server.shutdown(), called from another thread), so serve() returns and exits 0.
Never wait longer than grace_seconds: after that the platform kills the process anyway.

"""

from __future__ import annotations

import signal
import threading
import time


def install(server, app, grace_seconds: float = 25.0) -> None:
    """Install a SIGTERM handler for this server and app."""

    def drain() -> None:
        deadline = time.monotonic() + grace_seconds
        while app.in_flight() > 0 and time.monotonic() < deadline:
            time.sleep(0.05)                       # let running requests finish
        server.shutdown()                          # serve_forever() returns; serve() cleans up and exits 0

    def on_sigterm(signum, frame) -> None:
        if app.draining:
            return
        app.draining = True                        # /healthz answers 503: the load balancer stops sending traffic
        print("SIGTERM: draining", flush=True)
        threading.Thread(target=drain, name="drain", daemon=True).start()   # shutdown() must not run on this thread

    signal.signal(signal.SIGTERM, on_sigterm)
