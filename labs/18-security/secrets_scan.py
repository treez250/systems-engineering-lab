"""Find secrets that were committed by mistake.

MODULE 18 CHALLENGE - you write scan(). Tests: ./lab check 18

Report a finding for each line that contains:
  * an AWS access key id: AKIA followed by 16 upper-case letters or digits
  * a private key block: -----BEGIN ... PRIVATE KEY-----
  * an assignment to a secret-sounding name (password, secret, token, api_key, connection_string,
    case-insensitive) with a quoted value of 12+ characters whose Shannon entropy is at least 3.5 bits
    per character. Low-entropy values such as "changeme_changeme" are placeholders: ignore them.
Skip files larger than 1 MB and anything under .git/, var/ or node_modules/.
Return findings as (relative path, line number, kind) tuples, sorted.
"""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path


def entropy(text: str) -> float:
    """Shannon entropy in bits per character. Provided."""
    counts = Counter(text)
    return -sum(n / len(text) * math.log2(n / len(text)) for n in counts.values()) if text else 0.0


def scan(root: str | Path) -> list[tuple[str, int, str]]:
    raise NotImplementedError("Module 18 challenge: implement scan()")
