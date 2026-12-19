# Module 18 reference solution

Spoilers. See it with `./lab solution 18`.

```python
# 1. injection
pattern = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
conn.execute("SELECT id, tenant, note FROM calls WHERE tenant = ? AND note LIKE ? ESCAPE '\\'", (tenant, pattern))

# 2. object-level authorization
conn.execute("SELECT id, tenant, path FROM recordings WHERE id = ? AND tenant = ?", (recording_id, tenant))

# 3. passwords
salt = os.urandom(16)
digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
stored = f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"
# verify: recompute with the stored salt and iterations, then hmac.compare_digest

# 4. tokens
if header.get("alg") != "HS256": return None
if not hmac.compare_digest(signature_b64, expected): return None
if claims["exp"] <= now: return None

# 5. token bucket per key
tokens = min(capacity, tokens + (now - last) * refill_per_second)
allowed = tokens >= 1   # then spend one
```

## Measured on the author's Mac

Before: 0 of 5 attacks blocked (10 foreign calls via injection; tenant-b's recording returned; alice cracked instantly by table; forged token accepted; 40 of 40 guesses checked). After: 5 of 5 blocked; precomputed table cracked nobody; one-at-a-time guessing ran at about 18 guesses a second and still found alice's weak password after 27 guesses.

## The questions

1. A 403 confirms the recording exists, which itself leaks information (and lets an attacker enumerate ids). 404 treats "not yours" as "not there".
2. Rejecting common or breached passwords at sign-up (in the sign-up handler), and multi-factor authentication or passkeys at sign-in (so a guessed password alone is not enough). Single sign-on with Entra ID moves both to Microsoft.
3. Spread guesses across IPs, one or two per account per IP. Add a per-account limit regardless of source, progressive delays, alerts on many failures per account, MFA, and an edge WAF that recognizes credential-stuffing patterns.
4. A good answer: sign-in to Entra ID; secrets to Key Vault via managed identity; per-tenant API rate limits in API Management; IP-level limits and WAF rules in Front Door; posture checks in Defender for Cloud.

## Challenge

Three regular expressions (AWS key id, private key header, secret-named assignment with a 12+ character quoted value) plus an entropy threshold of 3.5 bits per character to skip placeholders. Skip `.git`, `var`, `node_modules` and files over 1 MB; skip binary files that fail to decode. This repository scans clean, because every fake secret in the tests is assembled at runtime. GitHub's scanning knows hundreds of provider-specific formats, verifies some with the provider, and blocks the push before the secret is public.
