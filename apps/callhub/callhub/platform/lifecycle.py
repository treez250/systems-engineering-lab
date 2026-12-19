"""What CallHub does when the platform asks it to stop.

MODULE 19 (containers and deploys) - you write install(). Tests: ./lab check 19

Azure Container Apps, Kubernetes and Docker all stop a container the same way: they send SIGTERM,
wait for a grace period (30 seconds by default in Kubernetes), then send SIGKILL. In between,
the app must:
  1. report itself as not ready (app.draining = True makes /healthz answer 503), so no new traffic
     is routed to it,
  2. let requests that are already running finish (app.in_flight() counts them),
  3. stop the server (server.shutdown(), called from another thread), so serve() returns and exits 0.
Never wait longer than grace_seconds: after that the platform kills the process anyway.

STARTER VERSION: does nothing, so SIGTERM kills the process at once, in the middle of whatever it was doing.
"""

from __future__ import annotations


def install(server, app, grace_seconds: float = 25.0) -> None:
    """Install a SIGTERM handler for this server and app."""
    return None
