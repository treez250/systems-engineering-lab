#!/usr/bin/env python3
"""Lose a response on purpose, then retry the way a careful client does.

Step 1 sends a create request and hangs up before reading the answer (like a client timeout).
Step 2 sends the same request again with the same Idempotency-Key.
Then it counts how many call sessions exist for that key.

Usage:  python3 labs/01-api/lost_response.py      (CallHub must be running: ./lab serve)
"""

from __future__ import annotations

import argparse
import json
import socket
import time
import uuid

import race

KEY = race.KEY


def send_and_hang_up(port: int, idempotency_key: str, marker: str) -> None:
    body = json.dumps({"destination": "queue:demo-queue", "metadata": {"race": marker}}).encode()
    request = (f"POST /v1/call-sessions HTTP/1.1\r\nHost: 127.0.0.1\r\nAuthorization: Bearer {KEY}\r\n"
               f"Content-Type: application/json\r\nIdempotency-Key: {idempotency_key}\r\n"
               f"Content-Length: {len(body)}\r\n\r\n").encode() + body
    with socket.create_connection(("127.0.0.1", port)) as sock:
        sock.sendall(request)  # the server gets the whole request...
    # ...and we close without reading. The answer is lost.


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    marker = uuid.uuid4().hex[:8]
    key = f"lost-{marker}"
    send_and_hang_up(args.port, key, marker)
    print("1. sent a create request and hung up before the answer arrived")
    time.sleep(0.5)
    status, data, replayed = race.create(args.port, key, marker)
    print(f"2. retried with the same key: HTTP {status}{', replayed' if replayed else ''}")
    created = race.count_created(args.port, marker)
    print(f"call sessions that exist for this key: {created}")
    print("SAFE: the retry did not repeat the work." if created == 1 else "UNSAFE: the retry created a second call.")
    return 0 if created == 1 else 1


if __name__ == "__main__":
    raise SystemExit(main())
