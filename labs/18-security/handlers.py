"""The logic behind CallHub's admin API. Five of these functions have a security flaw.

MODULE 18 (security basics) - you fix them. Tests: ./lab check 18. Attacks: python3 labs/18-security/attack.py

Each flaw is real and common (they are all in the OWASP API Security Top 10 or the OWASP Top 10).
Fix the flaw without breaking the legitimate use; the tests check both.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import sqlite3
import time


# 1. INJECTION ----------------------------------------------------------------
def search_calls(conn: sqlite3.Connection, tenant: str, text: str) -> list[dict]:
    """Calls of this tenant whose note contains text."""
    sql = f"SELECT id, tenant, note FROM calls WHERE tenant = '{tenant}' AND note LIKE '%{text}%'"
    return [dict(zip(("id", "tenant", "note"), row)) for row in conn.execute(sql)]


# 2. BROKEN OBJECT LEVEL AUTHORIZATION -----------------------------------------
def get_recording(conn: sqlite3.Connection, tenant: str, recording_id: int) -> dict | None:
    """One recording, for the signed-in tenant. None if it does not exist (or is not theirs)."""
    row = conn.execute("SELECT id, tenant, path FROM recordings WHERE id = ?", (recording_id,)).fetchone()
    return dict(zip(("id", "tenant", "path"), row)) if row else None


# 3. PASSWORD STORAGE -------------------------------------------------------------
def hash_password(password: str) -> str:
    """A string safe to store. Must be salted and slow: PBKDF2-HMAC-SHA256, a random 16-byte salt,
    ITERATIONS rounds, stored as "pbkdf2_sha256$<iterations>$<salt hex>$<hash hex>"."""
    return hashlib.sha256(password.encode()).hexdigest()


def verify_password(password: str, stored: str) -> bool:
    """True if password matches stored. Compare in constant time (hmac.compare_digest)."""
    return hashlib.sha256(password.encode()).hexdigest() == stored


ITERATIONS = 600_000   # OWASP's 2023 recommendation for PBKDF2-HMAC-SHA256


# 4. SIGNED TOKENS ------------------------------------------------------------------
def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def make_token(user: str, tenant: str, secret: bytes, ttl_seconds: int = 3600, now: float | None = None) -> str:
    """A JWT-shaped token: header.payload.signature, signed with HMAC-SHA256. Provided."""
    now = time.time() if now is None else now
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = _b64(json.dumps({"sub": user, "tenant": tenant, "exp": int(now + ttl_seconds)}).encode())
    signature = _b64(hmac.new(secret, f"{header}.{payload}".encode(), hashlib.sha256).digest())
    return f"{header}.{payload}.{signature}"


def verify_token(token: str, secret: bytes, now: float | None = None) -> dict | None:
    """The token's claims if it is genuine and not expired, else None."""
    try:
        header_b64, payload_b64, signature_b64 = token.split(".")
        header = json.loads(_unb64(header_b64))
        claims = json.loads(_unb64(payload_b64))
    except (ValueError, json.JSONDecodeError):
        return None
    if header.get("alg") == "none":
        return claims                                   # "unsigned tokens are fine in development"
    expected = _b64(hmac.new(secret, f"{header_b64}.{payload_b64}".encode(), hashlib.sha256).digest())
    if signature_b64 != expected:
        return None
    return claims


# 5. RATE LIMITING -------------------------------------------------------------------
class RateLimiter:
    """Token bucket per key (for example "login:<ip>:<user>"): `capacity` tries, refilling
    `refill_per_second` tokens a second. allow(key) spends one token, or returns False if none are left."""

    def __init__(self, capacity: int = 5, refill_per_second: float = 0.1, clock=time.monotonic):
        self.capacity, self.refill, self.clock = capacity, refill_per_second, clock

    def allow(self, key: str) -> bool:
        return True
