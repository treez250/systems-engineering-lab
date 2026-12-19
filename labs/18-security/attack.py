#!/usr/bin/env python3
"""Attack the admin API five ways and report what got through. Run it before and after your fixes.

Usage:  python3 labs/18-security/attack.py
Every attack targets a server this script starts on your own machine. Never point attack code at
systems you do not own or have written permission to test.
"""

from __future__ import annotations

import base64
import hashlib
import http.client
import json
import sys
import time

SLOW_GUESS = None
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import app as app_mod  # noqa: E402

COMMON = [f"{w}{y}" for w in ("password", "summer", "winter", "sunflower", "welcome", "letmein", "dragon", "monkey",
                               "qwerty", "football", "baseball", "shadow", "master", "hello", "freedom", "whatever",
                               "trustno1", "iloveyou", "princess", "starwars") for y in ("", "1", "123", "2024", "2025", "2026", "!")]


def call(port, method, path, body=None, token=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
    r = conn.getresponse()
    data = json.loads(r.read() or b"{}")
    conn.close()
    return r.status, data


def b64(d: bytes) -> str:
    return base64.urlsafe_b64encode(d).rstrip(b"=").decode()


def run() -> list[tuple[str, bool, str]]:
    app = app_mod.AdminApp()
    server = app_mod.serve(app)
    port = server.server_address[1]
    results = []
    _, login = call(port, "POST", "/login", {"user": "alice", "password": "sunflower2026"})
    token = login["token"]

    _, found = call(port, "GET", "/calls?q=" + quote("x' OR 1=1 --"), token=token)
    leaked = [c for c in found.get("data", []) if c["tenant"] != "tenant-a"]
    results.append(("SQL injection: read other tenants' calls", bool(leaked), f"{len(leaked)} foreign calls returned"))

    status, rec = call(port, "GET", "/recordings/2", token=token)   # recording 2 belongs to tenant-b
    results.append(("Object-level auth: fetch tenant-b's recording", status == 200, f"HTTP {status}"))

    stolen = app.db.execute("SELECT name, password_hash FROM users").fetchall()   # pretend a backup leaked
    table = {hashlib.sha256(p.encode()).hexdigest(): p for p in COMMON}            # built once, works on everyone
    cracked = [(n, table[h]) for n, h in stolen if h in table]
    results.append(("Stolen hashes: precomputed table of 140 passwords", bool(cracked), f"cracked {cracked or 'none'}"))
    global SLOW_GUESS
    SLOW_GUESS = None
    if not cracked and all("$" in h for _, h in stolen):                         # salted: must guess per user
        t0 = time.perf_counter()
        name, stored = stolen[0]
        for n, guess in enumerate(COMMON, 1):
            if app.h.verify_password(guess, stored):
                SLOW_GUESS = (name, guess, n, time.perf_counter() - t0)
                break
            if time.perf_counter() - t0 > 10:
                break

    header = b64(json.dumps({"alg": "none", "typ": "JWT"}).encode())
    payload = b64(json.dumps({"sub": "alice", "tenant": "tenant-b", "exp": int(time.time()) + 3600}).encode())
    status, forged = call(port, "GET", "/calls?q=", token=f"{header}.{payload}.")
    results.append(("Forged token (alg none) as tenant-b", status == 200, f"HTTP {status}"))

    checked = 0
    for guess in COMMON[:40]:
        status, _ = call(port, "POST", "/login", {"user": "bob", "password": guess})
        checked += status != 429
    results.append(("Brute-force bob's password: 40 tries", checked > 5, f"{checked} of 40 tries were checked"))
    server.shutdown()
    server.server_close()
    return results


def main() -> int:
    results = run()
    print(f"{'attack':58}{'result':12}detail")
    for name, succeeded, detail in results:
        print(f"{name:58}{'SUCCEEDED' if succeeded else 'BLOCKED':12}{detail}")
    blocked = sum(not s for _, s, _ in results)
    print(f"\n{blocked} of {len(results)} attacks blocked.")
    if SLOW_GUESS:
        name, guess, n, seconds = SLOW_GUESS
        print(f"\nBut: guessing {name}'s password one try at a time still found '{guess}' after {n} guesses "
              f"({seconds:.1f} s, {n / seconds:.0f} guesses a second). Slow hashing protects strong passwords, "
              f"not weak ones: also reject common and breached passwords when people choose them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
