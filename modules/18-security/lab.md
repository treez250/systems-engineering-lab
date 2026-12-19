# Module 18 lab: five attacks, five fixes

Every attack in this lab targets a server the script starts on your own machine. Never point attack code at systems you do not own or have written permission to test.

**Time: about 5 hours in all.** Study guide 50 min, lab 2 h 50 min, challenge 45 min, review 25 min. Each stage below shows its own time.

**Warm-up first:** about 6 h 58 min. Rebuild modules 0 to 17 from memory before you start: follow [the warm-up](warmup.md).



## Before you start (2 min)

Start a branch for this module. New to Git? Do [Module 0](../00-git/README.md) first.

```bash
git switch main
git pull
git switch -c module-18-security
```

## Stage 1. Run the baseline (15 min)

```bash
python3 labs/18-security/attack.py
```

On the starter:

```text
attack                                                    result      detail
SQL injection: read other tenants' calls                  SUCCEEDED   10 foreign calls returned
Object-level auth: fetch tenant-b's recording             SUCCEEDED   HTTP 200
Stolen hashes: precomputed table of 140 passwords         SUCCEEDED   cracked [('alice', 'sunflower2026')]
Forged token (alg none) as tenant-b                       SUCCEEDED   HTTP 200
Brute-force bob's password: 40 tries                      SUCCEEDED   40 of 40 tries were checked

0 of 5 attacks blocked.
```

Read `labs/18-security/attack.py`. For each attack, find the line that does the damage.

- [ ] I can explain each of the five attacks in one sentence

## Stage 2. Find each flaw (25 min)

Open `labs/18-security/handlers.py`. Before fixing anything, mark the exact line behind each attack, and write the rule from the study guide that it breaks.

Then try one yourself. Start the API (`python3 labs/18-security/app.py`), sign in as alice, and use the token:

```bash
TOKEN=$(curl -s -X POST localhost:8085/login -d '{"user": "alice", "password": "sunflower2026"}' | python3 -c "import sys, json; print(json.load(sys.stdin)['token'])")
curl -s "localhost:8085/recordings/2" -H "Authorization: Bearer $TOKEN"
```

Recording 2 belongs to tenant-b. Stop the API with Ctrl-C.

```bash
./lab check 18
```

- [ ] Five flaws marked, each with its rule

## Stage 3. Fix them (1 h 30 min)

1. **`search_calls`:** placeholders (`?`) for both the tenant and the pattern. Escape `%` and `_` in the user's text and add `ESCAPE '\'`, so a `%` they type is a literal percent sign.
2. **`get_recording`:** add `AND tenant = ?` to the query.
3. **`hash_password` / `verify_password`:** `os.urandom(16)` salt; `hashlib.pbkdf2_hmac("sha256", password, salt, ITERATIONS)`; store `pbkdf2_sha256$iterations$salt$hash`; verify by recomputing with the stored salt and comparing with `hmac.compare_digest`.
4. **`verify_token`:** refuse anything but `HS256`; compare signatures with `hmac.compare_digest`; refuse a missing or past `exp`.
5. **`RateLimiter`:** per key, keep `(tokens, last_time)`; add `elapsed * refill_per_second`, capped at `capacity`; spend one token or refuse. Guard it with a lock.

Stuck for more than 30 minutes? `./lab solution 18` shows the reference as a diff.

- [ ] `HandlerTest` passes

## Stage 4. Attack again, and explain (30 min)

```bash
python3 labs/18-security/attack.py
```

With the reference solution:

```text
SQL injection: read other tenants' calls                  BLOCKED     0 foreign calls returned
Object-level auth: fetch tenant-b's recording             BLOCKED     HTTP 404
Stolen hashes: precomputed table of 140 passwords         BLOCKED     cracked none
Forged token (alg none) as tenant-b                       BLOCKED     HTTP 401
Brute-force bob's password: 40 tries                      BLOCKED     5 of 40 tries were checked

5 of 5 attacks blocked.

But: guessing alice's password one try at a time still found 'sunflower2026' after 27 guesses
(1.5 s, 18 guesses a second). Slow hashing protects strong passwords, not weak ones.
```

Answer in `results/18-security.md`:

1. Why does the recording lookup return 404, not 403, for another tenant's recording?
2. Alice's password still fell. Which two further changes would have saved her, and where would each live?
3. The rate limit is per IP and user. What does an attacker with 1,000 IP addresses do, and what would you add?
4. For CallHub on Azure: which of these would you move to Entra ID, Key Vault, API Management or Front Door?

**What this does not prove:**

- That the app has no other flaws: five tests are not a security review.
- Anything about the network, TLS, the operating system or dependencies.

- [ ] Results file written

## Stage 5. Save it to Git (10 min)

```bash
./lab check 18
git status
git add -A
git status
git commit -m "Module 18: five API flaws fixed"
git push -u origin module-18-security
gh pr create --fill --base main
```

The second `git status` should list your work (labs/18-security/handlers.py, results/18-security.md) and nothing from `var/`. If something does not belong, take it out with `git restore --staged <file>` before you commit.

Open the pull request page (`gh pr view --web`) and read "Files changed" as a reviewer would. Merge it after the challenge, or now if you skip the challenge (the commands are at the end of the challenge).

- [ ] My work is committed, pushed, and has an open pull request

## Challenge: a secret scanner (45 min)

Keys in git are found by bots within minutes of a push to a public repository. Implement `scan()` in `labs/18-security/secrets_scan.py`: AWS access key ids, private key blocks, and high-entropy values assigned to secret-sounding names, skipping `.git`, `var` and `node_modules`. The rules are in its docstring.

The last check runs your scanner on this whole repository, which is public: it must find nothing. Then turn on GitHub's own secret scanning and push protection for your repository (Settings, then Code security), and compare: what does GitHub catch that yours does not?

When the challenge passes, save it to the same pull request, then merge:

```bash
./lab check 18
git add -A
git status
git commit -m "Module 18 challenge"
git push
gh pr merge --merge --delete-branch
git switch main
git pull
```

Next: [review](review.md).
