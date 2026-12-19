# Module 18 review (25 min)

## Cheat sheet

- Parameterized queries, always. Escape LIKE wildcards in user text.
- Every object lookup includes the owner. Return "not found", not "forbidden".
- Passwords: salted and slow (Argon2id, or PBKDF2-HMAC-SHA256 with 600,000 rounds). Compare in constant time.
- Also reject common and breached passwords. Prefer passkeys and single sign-on.
- Tokens: the server picks the algorithm; check the signature in constant time; check expiry. Signed is not encrypted.
- Rate limit sign-in by user and by source; add lockout and alerts.
- Secrets live in a vault, read with a managed identity. Scan for leaks before and after pushing.
- Azure: Entra ID, Key Vault, managed identities, API Management, Front Door WAF, Defender for Cloud.

## Flashcards

<details><summary>Why do parameterized queries stop SQL injection?</summary>

The values are sent separately from the SQL text, so the database never parses user input as SQL.

</details>

<details><summary>What is broken object-level authorization?</summary>

The API checks that you are signed in, but not that the object you asked for is yours, so changing an id reveals someone else's data.

</details>

<details><summary>What does a salt defeat?</summary>

Precomputed tables, and cracking everyone at once: each hash must be attacked separately.

</details>

<details><summary>Why is "alg: none" dangerous?</summary>

If the server lets the token choose its algorithm, an attacker can send an unsigned token with any claims.

</details>

<details><summary>Why compare secrets in constant time?</summary>

A normal comparison stops at the first different character, so timing can reveal how much of a guess was right.

</details>

<details><summary>What does a managed identity remove?</summary>

The secret: the app gets tokens from Azure for its own identity, so there is no key or password to store or leak.

</details>

## Interview questions

**1. How do you store passwords?**
Never in plain text or with a fast hash. Use a slow, salted algorithm: Argon2id, or PBKDF2-HMAC-SHA256 at a high iteration count, with a unique random salt per password and a constant-time comparison. Check new passwords against breached lists, and prefer passkeys or single sign-on where possible.

**2. How do you prevent one tenant seeing another's data?**
Derive the tenant from the authenticated identity, never from the request body or URL, and include it in every query. Test it with two tenants. Consider row-level security in the database as a second layer.

**3. What would you check first in a new API's security review?**
Authorization on every object endpoint, authentication and token handling, input handling (injection), rate limits on expensive and sensitive operations, secret handling, and what errors reveal.

## Explain it without notes

Explain to a product manager why changing one number in a URL can be a data breach, and what one line of SQL fixes it.

## Write a decision record

`docs/architecture/adr-1801-identity-and-secrets.md`: how CallHub users sign in (Entra ID or local passwords), where secrets live, how services authenticate to each other, and where rate limits are enforced.

## Portfolio write-up

```markdown
## Five common API flaws, exploited and fixed

**Problem.** An admin API allowed injection, cross-tenant access, crackable passwords, forged tokens and unlimited guessing.
**Approach.** (parameterized queries; owner checks; PBKDF2 with salt; strict token verification; token-bucket rate limiting; a secret scanner)
**Evidence.** (attack.py: 0 of 5 blocked before, 5 of 5 after; the weak-password caveat)
**Tradeoffs.** (slower sign-in by design; rate limits need tuning)
**Next improvement.** (for example: breached-password checks and Entra ID sign-in)
```
