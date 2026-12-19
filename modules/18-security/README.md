# Module 18. Security basics: break it, then fix it

Inspired by the OWASP Top 10 (2021 edition), the OWASP API Security Top 10 (2023 edition) and the OWASP Password Storage Cheat Sheet.
Time: about 5 hours in all (study guide 50 min, lab 2 h 50 min, challenge 45 min, review 25 min). You build: fixes for five real flaws in a small admin API (injection, broken object-level authorization, weak password storage, forged tokens, unlimited login attempts), proven by an attack script. Challenge: a secret scanner.

![Five attacks and where each one is stopped](diagram.svg)

## The problem, as a story

CallHub gets an admin API: sign in, search your calls, download a recording. It works and the demo goes well.

Then someone types `x' OR 1=1 --` into the search box and sees every tenant's calls. Someone else changes `/recordings/1` to `/recordings/2` and downloads another company's call. A database backup leaks, and half the passwords are recovered in a second. A token with `"alg": "none"` is accepted. A script tries 10,000 passwords against one account and nothing slows it down.

None of these needs a clever attacker. All five are on OWASP's lists because they keep happening.

## The five flaws, and the rule behind each fix

| Flaw | What goes wrong | The rule |
|---|---|---|
| Injection (OWASP A03) | User text becomes part of the SQL | Never build queries from strings. Use parameters |
| Broken object-level authorization (API1) | The app checks you are signed in, not that the thing is yours | Every lookup includes the owner. "Not yours" looks like "not found" |
| Weak password storage (A02) | Unsalted fast hashes fall to precomputed tables | Salted, deliberately slow hashing: Argon2id, or PBKDF2-HMAC-SHA256 with 600,000 rounds |
| Forged tokens (A07, API2) | The token chooses its own algorithm, or nobody checks expiry | Fix the algorithm on the server; check the signature in constant time; check expiry |
| Unlimited attempts (API4) | Guessing is free | Rate limit by user and by source; slow down, then lock |

## Vocabulary

| Term | Plain meaning |
|---|---|
| Authentication | Who are you? |
| Authorization | What are you allowed to do, to which objects? |
| Parameterized query | SQL with placeholders; values are sent separately, never as SQL |
| Salt | Random bytes stored with each password hash, so equal passwords hash differently |
| Key stretching | Hashing slowly on purpose, so each guess costs the attacker time |
| JWT | A signed token: header, claims, signature. Signed is not encrypted: anyone can read the claims |
| Token bucket | A rate limiter: each try spends a token; tokens refill at a fixed rate |
| Constant-time compare | Comparing secrets without leaking, through timing, how many characters matched |
| Least privilege | Every user, service and key gets only the access it needs |
| Defense in depth | Several layers, so one mistake is not a breach |

## What slow hashing does, and does not, do

In the lab, unsalted SHA-256 hashes fell to a precomputed table instantly. With PBKDF2 at 600,000 rounds, the same attacker managed about 18 guesses a second per user. That stops precomputed tables and makes strong passwords impractical to guess.

It does not save a weak password. `sunflower2026` was still found after 27 guesses. So also check new passwords against lists of common and breached passwords (NIST SP 800-63B recommends this), offer passkeys, and prefer single sign-on.

## On Azure

- **Sign-in:** Microsoft Entra ID (OpenID Connect) instead of your own passwords where you can. Then the password problem is Microsoft's.
- **Secrets:** Azure Key Vault, read with a **managed identity**, so there is no secret in code or in environment files to leak.
- **Rate limiting at the edge:** Azure API Management policies, or Azure Front Door with its web application firewall.
- **Posture:** Microsoft Defender for Cloud flags misconfigurations; GitHub secret scanning and push protection catch committed keys.

## When to use it, and what it costs

- Always. These are the minimum for anything on the internet.
- Costs: some friction (rate limits, MFA), slower sign-in (slow hashing is slow on purpose), and discipline in code review.
- Failure modes: authorization checks in the UI but not the API; secrets in git history; trusting what a client sends (tenant ids, roles, algorithms); errors that tell an attacker which part was wrong.

## On a voice platform

Call recordings and transcripts are some of the most sensitive data a business has. Every recording, transcript and call record lookup must include the tenant (module 1 did this from the start: the tenant comes from the API key). SIP and the admin portal are brute-forced constantly: rate limit both. Toll fraud usually starts with a guessed extension password.

## Read

- [OWASP Top 10, 2021 edition](https://owasp.org/Top10/2021/) (the codes A02, A03, A07 used here). A 2025 edition is now out at [owasp.org/Top10](https://owasp.org/Top10/): compare the two
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [Azure Key Vault overview](https://learn.microsoft.com/azure/key-vault/general/overview), Microsoft Learn

## Files you will touch

- `labs/18-security/handlers.py`: all five fixes
- `labs/18-security/secrets_scan.py`: the challenge

Next: [the lab](lab.md).
