"""Clients for the carrier that actually places calls.

SimulatedProvider answers instantly in-process. HttpProvider talks to a real
HTTP service, such as the fake carrier in labs/common/fake_provider.py.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request


class ProviderError(RuntimeError):
    pass


class SimulatedProvider:
    name = "simulated"

    def place_call(self, session_id: str, destination: str) -> str:
        return "sim_" + session_id.split("_", 1)[1]


class HttpProvider:
    name = "http"

    def __init__(self, base_url: str, timeout_seconds: float | None = None, send_idempotency_key: bool = False):
        self.base_url = base_url.rstrip("/")
        # STARTER: no timeout. If the carrier hangs, this call hangs, and so does the dialer.
        self.timeout_seconds = timeout_seconds
        # STARTER: no idempotency key. A retry after a lost response places a second call.
        self.send_idempotency_key = send_idempotency_key

    def place_call(self, session_id: str, destination: str) -> str:
        body = json.dumps({"destination": destination, "reference": session_id}).encode()
        headers = {"Content-Type": "application/json"}
        if self.send_idempotency_key:
            headers["Idempotency-Key"] = session_id
        request = urllib.request.Request(f"{self.base_url}/calls", data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                return json.loads(response.read())["id"]
        except urllib.error.HTTPError as exc:
            raise ProviderError(f"carrier returned HTTP {exc.code}") from exc


def make_provider(provider_url: str | None):
    # REFERENCE SOLUTION (module 06): a timeout on every call, and an idempotency key so a retry
    # after a lost answer cannot place a second call.
    if not provider_url:
        return SimulatedProvider()
    return HttpProvider(provider_url, timeout_seconds=2.0, send_idempotency_key=True)
